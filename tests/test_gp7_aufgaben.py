# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 28.12.2026 - Aufgaben 1 bis 8.

* F1  Namen ausserhalb von ASCII in einer ``.ffpkg``: echte Namen statt "?", beim Bauen und beim Entpacken
* F2  Umlaute in den Namen eines PS5-Pakets kommen nach dem Entpacken richtig an (Rechner und Konsole)
* F3  Die Vorabpruefung urteilt je Format, wie der Schreiber es dann tut
* F4  ``--temp`` gilt auch fuer das Entpacken eines Archivs
* F5  Der Platz fuer ein entpacktes Archiv wird vorher geprueft, auch in der Sammelkonvertierung und auf der Kommandozeile
* F6  Der Zielbedarf im Strom ist die Groesse des neuen Abbilds, nicht der Spitzenbedarf beim Entpacken
* F7  Aufgabe 8 erkennt eine abgeschnittene ``.ffpkg``
* F8  "Jeder Block stimmt" steht nur nach der vollstaendigen Pruefung im Protokoll
* F9  Ein Zielordner im Spielordner wird vor dem Bau abgelehnt
* F10 Die Zeile zur Ruecklese-Pruefung nennt das Format, das gebaut wurde
"""
from __future__ import annotations

import ast
import contextlib
import hashlib
import io
import json
import os
import queue
import sys
import tempfile
import threading
import types
import unittest
import zipfile
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402,F401
import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.modules.ffpkg_validator import FfpkgValidator   # noqa: E402
from ps5_validator.utils import abbild_strom                 # noqa: E402
from ps5_validator.utils import i18n                         # noqa: E402
from ps5_validator.utils import param_manifest               # noqa: E402
from ps5_validator.utils import pkg_direkt as pd             # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz       # noqa: E402
from ps5_validator.utils import spielbaum as sb              # noqa: E402
from ps5_validator.utils import ufs2_schreiber as us         # noqa: E402
from ps5_validator.utils import vorabpruefung as vp          # noqa: E402

GUI = APP.PS5ConverterGUI
SPRACHEN = ("de", "en", "es", "it", "fr")
GIB = 1 << 30
NAMEN = ("Media/日本.bin", "Mädia/schön größe.txt", "eboot.bin", "sce_sys/param.json")


def _t(schluessel: str, **w) -> str:
    return schluessel + ("|" + ",".join("%s=%s" % kv for kv in sorted(w.items())) if w else "")


def _roh(pfad: str) -> str:
    """Wie das Paketwerkzeug den Pfad nennt: jedes Byte des UTF-8-Namens als eigenes Zeichen."""
    return pfad.encode("utf-8").decode("latin-1")


class _Fortschritt:
    def __getattr__(self, _name):
        return lambda *a, **k: None


class _Ablage(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="gp7_aufg_")
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)

    def gui(self) -> "APP.PS5ConverterGUI":
        g = GUI.__new__(GUI)
        g._t = _t
        g.log = []
        g._append_to_log = g.log.append
        g._set_status = lambda _text: None
        g._fmt_bytes = lambda n: "%d B" % n
        g.is_running = True
        g.task_progress = 0.0
        g.progress_engine = _Fortschritt()
        g.root = None
        return g

    def spiel(self, *namen: str, ordner: str = "Spiel") -> Path:
        q = self.t / ordner
        for name in namen or NAMEN:
            p = q / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(name.encode() * 50)
        if (q / "sce_sys" / "param.json").is_file():
            (q / "sce_sys" / "param.json").write_text(json.dumps(param_manifest.create_default_param(
                title_id="PPSA00001", content_id="UP0000-PPSA00001_00-0000000000000000")), encoding="utf-8")
        return q


# ------------------------------------------------------------------------------------------------------------- F1
class FfpkgNamenTests(_Ablage):
    @staticmethod
    def _wie_ufs2tool(quelle: str, ziel: str) -> None:
        """``UFS2Tool newfs -D``, wie gemessen: jedes Zeichen ausserhalb von ASCII wird im Abbild zu "?"."""
        with sb.OrdnerBaum(quelle) as baum:
            eintraege = [(d.rel.encode("ascii", "replace").decode(), d.groesse, d.lesen) for d in baum.dateien()]
        us.planen(eintraege, (), profil=us.Ufs2Profil(32768, 4096, 4096, 8, 0)).schreiben(ziel)

    def _bauen(self, quelle: Path) -> "tuple[bool, APP.PS5ConverterGUI, Path, list]":
        g = self.gui()
        g.ffpkg_progress_queue = queue.Queue()
        g._extract_ufs2tool = lambda: "UFS2Tool.exe"
        (self.t / "temp").mkdir(exist_ok=True)
        g._mkdtemp = lambda prefix: tempfile.mkdtemp(prefix=prefix, dir=self.t / "temp")
        g._ensure_param_json = lambda _ordner: True
        befehle: list = []

        def lauf(befehl, **_k) -> int:
            befehle.append(befehl[1])
            self._wie_ufs2tool(str(quelle), befehl[-1] if befehl[1] == "newfs" else befehl[-2])
            return 0

        g._run_subprocess_logged = lauf
        g._validate_ffpkg_artifact = lambda pfad, **_k: {
            "ok": True, "detail": "", "sha256": hashlib.sha256(Path(pfad).read_bytes()).hexdigest()}
        ziel = self.t / "ergebnis.ffpkg"
        with mock.patch.object(APP, "_is_admin", lambda: True):
            ok = g._build_ffpkg_from_folder(str(quelle), str(ziel), task_index=0, task_label="x")
        return ok, g, ziel, befehle

    def test_der_bau_aus_einem_ordner_behaelt_die_namen(self) -> None:
        q = self.spiel()
        (q / "Lär").mkdir()
        ok, g, ziel, befehle = self._bauen(q)
        self.assertTrue(ok, g.log)
        with sb.Ufs2Baum(str(ziel)) as baum:
            inhalt = {d.rel: b"".join(d.lesen()) for d in baum.dateien()}
            self.assertIn("Lär", baum.ordner())
        self.assertEqual({n: (q / n).read_bytes() for n in NAMEN}, inhalt)
        self.assertEqual([], befehle, "UFS2Tool legt fuer diese Namen '?' an")
        self.assertEqual([], os.listdir(self.t / "temp"))
        zeilen = []
        while not g.ffpkg_progress_queue.empty():
            zeilen.append(g.ffpkg_progress_queue.get())
        self.assertTrue(any(z.get("kind") == "line" and "Adding files" in z.get("line", "") for z in zeilen), "Anzeige steht")

    def test_mit_ascii_namen_baut_weiter_ufs2tool(self) -> None:
        ok, g, _ziel, befehle = self._bauen(self.spiel("eboot.bin", "sce_sys/param.json"))
        self.assertTrue(ok, g.log)
        self.assertEqual(["newfs"], befehle)

    def test_ein_unvollstaendiges_ergebnis_ist_kein_erfolg(self) -> None:
        def zu_wenig(plan, ziel, **_k):
            us.planen([("eboot.bin", 1, lambda: iter([b"x"]))], (), profil=us.Ufs2Profil(32768, 4096, 4096, 8, 0)).schreiben(ziel)
        with mock.patch.object(abbild_strom, "ufs2_schreiben", zu_wenig):
            ok, g, ziel, _befehle = self._bauen(self.spiel())
        self.assertFalse(ok)
        self.assertFalse(ziel.exists())
        self.assertTrue(any("log.ffpkg_strom_unvollstaendig" in z for z in g.log), g.log)

    def test_der_schreiber_und_der_leser_kennen_utf8(self) -> None:
        ziel = str(self.t / "a.ffpkg")
        namen = [*NAMEN, "Mädia/" + "ü" * 127 + "a"]                       # genau 255 Bytes
        for profil in (us.Ufs2Profil(), us.Ufs2Profil(32768, 4096, 4096, 8, 0)):
            us.planen([(n, 3, lambda: iter([b"abc"])) for n in namen], ("Lär",), profil=profil).schreiben(ziel)
            with sb.Ufs2Baum(ziel) as baum:
                self.assertEqual(sorted(namen), [d.rel for d in baum.dateien()])

    def _abbild(self, namen: "dict[str, bytes]", zeit: "int | None" = None) -> str:
        """Eine ``.ffpkg``; die Namen kommen als Bytes hinein, damit auch der alte Schreiber sie bauen konnte."""
        platz = {rel: "".join(z if z.isascii() else "Q" * len(z.encode()) for z in rel) for rel in namen}
        ziel = self.t / "quelle.ffpkg"
        us.planen([(platz[rel], len(d), lambda d=d: iter([d])) for rel, d in namen.items()], (),
                  profil=us.Ufs2Profil(32768, 4096, 4096, 8, 0), zeit=zeit).schreiben(str(ziel))
        daten = ziel.read_bytes()
        for rel in namen:
            for alt, neu in zip(platz[rel].split("/"), rel.split("/")):
                daten = daten.replace(alt.encode(), neu.encode())
        ziel.write_bytes(daten)
        return str(ziel)

    def _entpacken(self, g, abbild: str, ziel: Path) -> bool:
        with mock.patch.object(APP, "_is_admin", lambda: False), \
                mock.patch.object(APP.PS5ConverterGUI, "_ffpkg_ueber_unterbefehl_entpacken", lambda *a, **k: False):
            return g._extract_ffpkg_to_folder_via_ufs2tool(abbild, str(ziel), status_prefix="", progress_start=0.0, progress_end=90.0)

    def test_das_entpacken_schreibt_die_echten_namen(self) -> None:
        inhalt = {"eboot.bin": b"\x7fELF", "Mädia/schön größe.txt": b"u" * 700, "Media/日本.bin": b"j" * 90000}
        g, ziel = self.gui(), self.t / "raus"
        self.assertTrue(self._entpacken(g, self._abbild(inhalt), ziel), g.log)
        self.assertEqual(inhalt, {p.relative_to(ziel).as_posix(): p.read_bytes() for p in ziel.rglob("*") if p.is_file()})
        self.assertEqual(90.0, g.task_progress)

    def test_das_entpacken_gibt_die_aenderungszeit_aus_dem_abbild_weiter(self) -> None:
        """Bis zum 28.12.2026 trug jede Datei die Uhrzeit des Entpackens."""
        zeit = 1_600_000_000                                 # 13.09.2020
        g, ziel = self.gui(), self.t / "raus"
        abbild = self._abbild({"eboot.bin": b"\x7fELF", "Mädia/schön.bin": b"u" * 9000, "Mädia/leer.bin": b""}, zeit=zeit)
        self.assertTrue(self._entpacken(g, abbild, ziel), g.log)
        self.assertEqual({"eboot.bin": zeit, "Mädia/schön.bin": zeit, "Mädia/leer.bin": zeit},
                         {p.relative_to(ziel).as_posix(): int(p.stat().st_mtime) for p in ziel.rglob("*") if p.is_file()})

    def test_laesst_sich_die_zeit_nicht_setzen_wird_trotzdem_entpackt(self) -> None:
        g, ziel = self.gui(), self.t / "raus"
        abbild = self._abbild({"eboot.bin": b"x", "Mädia/a.bin": b"a" * 100}, zeit=1_600_000_000)
        with mock.patch.object(os, "utime", side_effect=OSError(1, "nicht erlaubt")) as setzen:
            self.assertTrue(self._entpacken(g, abbild, ziel), g.log)
        self.assertEqual(2, setzen.call_count)
        self.assertEqual(b"a" * 100, (ziel / "Mädia" / "a.bin").read_bytes())

    def test_ein_abgebrochenes_entpacken_laesst_nichts_liegen(self) -> None:
        g, ziel = self.gui(), self.t / "raus"
        abbild = self._abbild({"eboot.bin": b"x", "Mädia/a.bin": b"a" * 100})
        lesen = sb.BaumDatei.lesen

        def dann_abbruch(datei, *a):
            g.is_running = False
            return lesen(datei, *a)

        with mock.patch.object(sb.BaumDatei, "lesen", dann_abbruch):
            self.assertFalse(self._entpacken(g, abbild, ziel))
        self.assertFalse(ziel.exists())
        self.assertIn("log.extraktion_abgebrochen", g.log)

    def test_reines_ascii_und_unlesbare_namen_bleiben_beim_bisherigen_weg(self) -> None:
        g = self.gui()
        weg = GUI._ffpkg_mit_eigenem_leser_entpacken
        self.assertIsNone(weg(g, self._abbild({"eboot.bin": b"x"}), str(self.t / "r"), status_prefix="", progress_start=0, progress_end=1))
        kaputt = Path(self._abbild({"eboot.bin": b"x", "Mädia/a.bin": b"a"}))
        kaputt.write_bytes(kaputt.read_bytes().replace("Mädia".encode(), b"M\xe4\xe4dia"))
        self.assertIsNone(weg(g, str(kaputt), str(self.t / "r"), status_prefix="", progress_start=0, progress_end=1))
        self.assertFalse((self.t / "r").exists())

    def test_was_der_strom_nicht_schreiben_kann_geht_nicht_an_ufs2tool(self) -> None:
        """Ein Name ueber 255 Bytes (128 Umlaute): bis dahin "wie bisher mit UFS2Tool" - und das legte "?" an."""
        methode = next(k for k in ast.walk(ast.parse(Path(APP.__file__).read_text(encoding="utf-8")))
                       if isinstance(k, ast.FunctionDef) and k.name == "_mode_exfat_umpacken_strom")
        zweige = [h for h in ast.walk(methode) if isinstance(h, ast.ExceptHandler) and "Ufs2SchreibFehler" in ast.dump(h.type or h)]
        self.assertEqual(1, len(zweige))
        self.assertIn("isascii", ast.dump(zweige[0]))
        self.assertIn("log.ffpkg_strom_fehler", ast.dump(zweige[0]))


# ------------------------------------------------------------------------------------------------------------- F2
class PaketnamenTests(_Ablage):
    INHALT = {"eboot.bin": b"x", "Mädia/schön größe.txt": b"u" * 60, "Media/日本.bin": b"j"}

    def _laufen(self, _werkzeug, argumente, **_k):
        """Das Werkzeug, wie gemessen: Es legt die Dateien unter den Latin-1-Namen an."""
        ziel = Path(argumente[2])
        liste = None
        if "--members" in argumente:
            liste = set(Path(argumente[argumente.index("--members") + 1]).read_text(encoding="utf-8").split("\n"))
        for rel, daten in self.INHALT.items():
            if liste is None or _roh(rel) in liste:
                p = ziel / _roh(rel)
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(daten)
        return 0, "OK - extracted\n"

    def _baum(self) -> "list[dict]":
        return ([{"path": _roh(r), "type": "file", "size": len(d)} for r, d in self.INHALT.items()]
                + [{"path": _roh("Mädia"), "type": "dir"}])

    def _dateien(self, ziel: Path) -> "dict[str, bytes]":
        return {p.relative_to(ziel).as_posix(): p.read_bytes() for p in ziel.rglob("*") if p.is_file()}

    def test_das_ganze_paket(self) -> None:
        for baum in (mock.Mock(return_value=self._baum()), mock.Mock(side_effect=wz.Fehler("kein list-inner"))):
            ziel = self.t / ("z%d" % len(os.listdir(self.t)))
            with mock.patch.object(wz, "laufen", self._laufen), mock.patch.object(wz, "baum", baum):
                self.assertTrue(wz.extrahieren("w", "p.pkg", str(ziel), arbeitsordner=str(self.t)))
            self.assertEqual(self.INHALT, self._dateien(ziel))
            self.assertEqual(["Media", "Mädia", "eboot.bin"], sorted(os.listdir(ziel)))

    def test_einzelne_dateien_in_einen_ordner_der_schon_welche_hat(self) -> None:
        ziel = self.t / "z"
        (ziel / "Mädia").mkdir(parents=True)
        (ziel / "Mädia" / "eigene.txt").write_bytes(b"bleibt")
        with mock.patch.object(wz, "laufen", self._laufen):
            self.assertEqual([], wz.mitglieder_extrahieren("w", "p", str(ziel), [_roh("Mädia/schön größe.txt")], arbeitsordner=str(self.t)))
        self.assertEqual({"Mädia/eigene.txt": b"bleibt", "Mädia/schön größe.txt": b"u" * 60}, self._dateien(ziel))
        self.assertEqual(["Mädia"], os.listdir(ziel))

    def test_eine_vorhandene_datei_wird_nicht_ersetzt_und_es_steht_da(self) -> None:
        ziel = self.t / "z"
        (ziel / "Media").mkdir(parents=True)
        (ziel / "Media" / "日本.bin").write_bytes(b"alt")
        gemeldet: list = []
        with mock.patch.object(wz, "laufen", self._laufen), mock.patch.object(wz, "baum", return_value=self._baum()):
            wz.extrahieren("w", "p.pkg", str(ziel), arbeitsordner=str(self.t), namen_geblieben=gemeldet.append)
        self.assertEqual(b"alt", (ziel / "Media" / "日本.bin").read_bytes())
        self.assertEqual([[_roh("Media/日本.bin")]], gemeldet)
        self.assertEqual(b"j", (ziel / _roh("Media/日本.bin")).read_bytes(), "die Datei aus dem Paket ist noch da")

    def test_ein_name_wird_nur_zurueckgerechnet_wenn_er_utf8_war(self) -> None:
        for roh, soll in ((_roh("Mädia/日本.bin"), "Mädia/日本.bin"), ("eboot.bin", "eboot.bin"), ("M\xe4dia/a", "M\xe4dia/a"),
                          ("日本.bin", "日本.bin"), ("M\xe4dia/" + _roh("größe"), "M\xe4dia/größe")):
            self.assertEqual(soll, wz.name_richtigstellen(roh))

    def test_die_umwandlung_meldet_was_stehen_blieb(self) -> None:
        g = self.gui()
        g._werkzeug_popen_extra = lambda: {}
        g._looks_like_dump_folder = lambda _o: True

        def extrahieren(*_a, namen_geblieben=None, **_k):
            namen_geblieben(["a", "b"])
            return "OK"

        with mock.patch.object(wz, "extrahieren", extrahieren):
            self.assertTrue(g._paket_entpacken("w", types.SimpleNamespace(anzeigename="x", pfad="x.pkg"), str(self.t / "z")))
        self.assertTrue(any("pkgquelle.namen_geblieben|beispiele=a, b,n=2" in z for z in g.log), g.log)

    def _uebertrag(self, **kw) -> "pd._Uebertrag":
        werte = dict(port=2121, fortsetzen=False, baum=self._baum(), passcode="", auf_fortschritt=None, abbruch=None, zeile=None,
                     popen_extra=None, arbeitsordner=None, versuche=1, pause=0.0)
        return pd._Uebertrag("w", "p.pkg", "127.0.0.1", "/data/spiel", **{**werte, **kw})

    def test_direkt_auf_die_konsole(self) -> None:
        u = self._uebertrag()
        ordner, ziele = [], []
        with mock.patch.object(pd.ftp, "ordner_sichern", lambda _v, pfad, _a: ordner.append(pfad)), \
                mock.patch.object(pd.ftp, "datei_senden", lambda _v, _s, _n, ziel, _ab, **_k: ziele.append(ziel)):
            u._senden(io.BytesIO(b"u" * 60), pd.Rahmen(_roh("Mädia/schön größe.txt"), 60, 0))
        self.assertEqual(["/data/spiel/Mädia/schön größe.txt"], ziele)
        self.assertEqual(["/data/spiel/Mädia"], ordner)

    def test_fortsetzen_erkennt_was_schon_auf_der_konsole_liegt(self) -> None:
        u = self._uebertrag(fortsetzen=True)
        u._verbinden = lambda: mock.Mock()
        offen: list = []
        u._schleife = offen.extend
        ordner: list = []
        with mock.patch.object(pd.ftp, "ordner_sichern", lambda _v, pfad, _a: ordner.append(pfad)), \
                mock.patch.object(pd.ftp, "schliessen", lambda _v: None), \
                mock.patch.object(pd.ftp, "fern_baum", lambda *_a: {r: len(d) for r, d in self.INHALT.items()}):
            stand = u.ausfuehren()
        self.assertEqual((3, []), (stand.uebersprungen, offen))
        self.assertIn("/data/spiel/Mädia", ordner)


# ------------------------------------------------------------------------------------------------------------- F3
class VorabTests(_Ablage):
    def test_die_schwere_ist_die_des_schreibers(self) -> None:
        mkpfs = str(PROJEKT / "MkPFS-1.1.0")
        if mkpfs not in sys.path:
            sys.path.insert(0, mkpfs)
        from mkpfs.pbar import Progress
        from mkpfs.pfs import BuildError, scan_liste
        from mkpfs.exfat_writer import ExfatBuildError, iter_exfat_image
        q = self.spiel()
        liste = [(n, 1, None) for n in NAMEN]
        with self.assertRaises(BuildError):
            scan_liste(liste, Progress(enabled=False))
        with self.assertRaises(ExfatBuildError):
            next(iter(iter_exfat_image(q)))
        us.namen_pruefen(liste)                                              # .ffpkg: geht
        a = vp.scan(str(q))
        for fmt, soll in (("exfat", ["fehler"]), ("ffpfs", ["fehler"]), ("ffpfsc", ["fehler"]), ("ffpkg", [])):
            self.assertEqual(soll, [b.schwere for b in vp.quellbefunde(a, fmt) if b.art == "nicht_ascii"], fmt)

    def test_ein_leerer_ordner_beendet_nur_den_exfat_bau(self) -> None:
        q = self.spiel("eboot.bin")
        (q / "Lär").mkdir()
        a = vp.scan(str(q))
        self.assertEqual({"exfat": "fehler", "ffpfs": "warnung", "ffpfsc": "warnung"},
                         {b.zusatz["format"]: b.schwere for f in vp.ABBILD_FORMATE for b in vp.quellbefunde(a, f)})

    def test_der_text_behauptet_nichts_ueber_exfat_bei_einem_anderen_format(self) -> None:
        for sprache in SPRACHEN:
            text = i18n.STRINGS["preflight.vorab_nicht_ascii"][sprache].format(n=1, beispiele="ä", format=".ffpfs")
            self.assertNotIn("exFAT", text)
            self.assertIn(".ffpfs", text)
            self.assertIn(".ffpkg", text)


# ------------------------------------------------------------------------------------------------------------- F4
class TempArchivTests(_Ablage):
    def test_temp_gilt_schon_beim_entpacken_des_archivs(self) -> None:
        archiv, temp = self.t / "spiel.7z", self.t / "arbeit"
        archiv.write_bytes(b"7z")
        temp.mkdir()
        app = mock.MagicMock()
        gesetzt: list = []
        app.temp_path.set.side_effect = gesetzt.append
        beim_entpacken: list = []

        def entpacken(*_a, **_k):
            beim_entpacken.append((list(gesetzt), app._cli_temp))
            return "", "", "Ende des Tests"

        app._archiv_blockierend_entpacken.side_effect = entpacken

        class Klasse:
            def __call__(self, *_a, **_k):
                return app

            def __getattr__(self, name):
                return getattr(GUI, name)

        args = APP._build_cli_parser().parse_args(["--cli", "--task", "1", "--source", str(archiv), "--dest", str(self.t), "--temp",
                                                   str(temp), "--yes"])
        fragen = {n: getattr(APP.messagebox, n) for n in ("askyesno", "askquestion", "askokcancel", "askyesnocancel", "askretrycancel",
                                                          "showerror", "showwarning", "showinfo")}
        with mock.patch.multiple(APP.messagebox, **fragen), mock.patch.object(APP, "_prepare_cli_streams", lambda: None), \
                mock.patch.object(APP.tk, "Tk", mock.MagicMock()), mock.patch.object(APP, "PS5ConverterGUI", Klasse()), \
                contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(2, APP._run_cli(args))
        self.assertEqual([([str(temp)], True)], beim_entpacken)


# ------------------------------------------------------------------------------------------------------------- F5, F6
class PlatzTests(_Ablage):
    def _archivgui(self, entpackt: int, strom: bool = False) -> "APP.PS5ConverterGUI":
        g = self.gui()
        g._archiv_wurzeln = lambda: []
        g._get_runtime_temp_dir = lambda anlegen=True: str(self.t)
        g._archiv_strom_gewaehlt = lambda: strom
        g._archiv_weitere_passwoerter = lambda: []
        g._archiv_herkunft = {}
        patcher = mock.patch.object(APP.archiv_quelle, "entpackte_groesse", return_value=entpackt)
        self.groesse = patcher.start()
        self.addCleanup(patcher.stop)
        return g

    def _zip(self) -> str:
        pfad = self.t / "spiel.zip"
        with zipfile.ZipFile(pfad, "w") as z:
            z.writestr("eboot.bin", b"x")
            z.writestr("sce_sys/param.json", "{}")
        return str(pfad)

    def test_das_blockierende_entpacken_prueft_den_platz_vorher(self) -> None:
        for frei, geht in ((150 * GIB, False), (162 * GIB, True)):
            g = self._archivgui(160 * GIB)
            with mock.patch.object(APP.shutil, "disk_usage", return_value=types.SimpleNamespace(free=frei, total=frei, used=0)), \
                    mock.patch.object(APP.archiv_quelle, "entpacken", side_effect=APP.archiv_quelle.ArchivFehler("bis hierher")) as lauf:
                _spiel, ordner, fehler = g._archiv_blockierend_entpacken(self._zip())
            self.assertEqual("", ordner)
            self.assertEqual(geht, lauf.called)
            self.assertIn("quelle.archiv_fehler" if geht else "quelle.archiv_platz_entpackt", fehler)

    def test_ein_zip_im_strom_wird_nicht_entpackt_und_braucht_den_platz_nicht(self) -> None:
        g = self._archivgui(160 * GIB, strom=True)
        g._archiv_schatten_anlegen = lambda *_a: "schatten"
        with mock.patch.object(APP.shutil, "disk_usage", return_value=types.SimpleNamespace(free=GIB, total=GIB, used=0)):
            self.assertEqual("schatten", g._archiv_blockierend_entpacken(self._zip(), schatten=True)[0])

    def test_aus_dem_aufgabenfaden_bleibt_das_fenster_unberuehrt(self) -> None:
        g = self._archivgui(5)
        g.root = mock.Mock()
        ergebnis: list = []
        faden = threading.Thread(target=lambda: ergebnis.append(g._archiv_entpackt_groesse(self._zip())))
        faden.start()
        faden.join()
        self.assertEqual([5], ergebnis)
        g.root.config.assert_not_called()

    def _bedarf(self, g, src: str, ziel: str, lz4_faellt_aus: bool = False) -> "tuple[int, int, int]":
        g._integration_gewuenscht = lambda: False
        g._estimate_unpack_space_requirement = lambda _s: None
        g._umhuellt_neu_packen = False
        g._dlc_nachbarn_bytes = lambda _s: 0
        g._lz4_strom_im_voraus_ausgeschlossen = lambda *_a: lz4_faellt_aus
        g._quellgroesse_ermitteln = lambda s: os.path.getsize(s)
        return g._platzbedarf_je_quelle(src, ziel)

    def test_ein_archiv_zaehlt_entpackt(self) -> None:
        archiv = self._zip()
        g = self._archivgui(100 * GIB)
        g._strom_weg_gewaehlt = g._strom_fuer_ordner_gewaehlt = lambda: False
        temp, ziel, _dump = self._bedarf(g, archiv, "exfat")
        self.assertGreaterEqual(temp, 100 * GIB, "das entpackte Archiv liegt im Arbeitsordner")
        self.assertEqual(int(100 * GIB * g._PLATZFAKTOR_ZIEL["exfat"]), ziel)
        g = self._archivgui(100 * GIB, strom=True)
        g._strom_weg_gewaehlt = g._strom_fuer_ordner_gewaehlt = lambda: True
        temp, ziel, dump = self._bedarf(g, archiv, "exfat")
        self.assertEqual((0, int(100 * GIB * g._PLATZFAKTOR_ZIEL["exfat"])), (temp, ziel), "ein ZIP im Strom wird nicht entpackt")
        self.assertLess(dump, 100 * GIB)

    def test_ein_zip_zaehlt_im_arbeitsordner_wenn_der_weg_einen_ordner_braucht(self) -> None:
        archiv = self._zip()
        for ziel, strom, lz4_faellt_aus in (("exfat", False, False), ("pkg", True, False), ("folder", True, False), ("exfat", True, True)):
            g = self._archivgui(100 * GIB, strom=True)
            g._strom_weg_gewaehlt = g._strom_fuer_ordner_gewaehlt = lambda strom=strom: strom
            with self.subTest(ziel=ziel, strom=strom, lz4_faellt_aus=lz4_faellt_aus):
                g._lz4 = lz4_faellt_aus
                self.assertGreaterEqual(self._bedarf(g, archiv, ziel, lz4_faellt_aus)[0], 100 * GIB)

    def test_ein_paket_aus_einem_container_braucht_am_ziel_nur_das_paket(self) -> None:
        g = self.gui()
        g._integration_gewuenscht = lambda: True
        g._quellgroesse_ermitteln = lambda _s: 60 * GIB
        g._estimate_unpack_space_requirement = lambda _s: 150 * GIB          # das Doppelte der Innengroesse
        g._umhuellt_neu_packen = False
        g._dlc_nachbarn_bytes = lambda _s: 0
        for quelle in ("spiel.ffpfsc", "spiel.ffpfs"):
            self.assertEqual(int(75 * GIB * g._PLATZFAKTOR_ZIEL["pkg"]), g._platzbedarf_je_quelle(quelle, "pkg")[1], quelle)

    def test_im_strom_zaehlt_am_ziel_das_neue_abbild(self) -> None:
        g = self.gui()
        for name in ("_strom_weg_gewaehlt", "_strom_nach_ffpkg_gewaehlt"):
            setattr(g, name, lambda: True)
        g._strom_nach_container_gewaehlt = g._strom_nach_ffpfs_gewaehlt = lambda ordner=False: True
        g._quellgroesse_ermitteln = lambda _s: 60 * GIB
        g._estimate_unpack_space_requirement = lambda _s: 150 * GIB          # das Doppelte der Innengroesse
        g._integration_gewuenscht = lambda: True
        g._umhuellt_neu_packen = False
        g._dlc_nachbarn_bytes = lambda _s: 0
        g._lz4_strom_im_voraus_ausgeschlossen = lambda *_a: False
        for ziel in ("ffpfsc", "ffpfs", "ffpkg", "exfat"):
            self.assertEqual(int(75 * GIB * g._PLATZFAKTOR_ZIEL[ziel]), g._platzbedarf_je_quelle("spiel.ffpfsc", ziel)[1], ziel)


# ------------------------------------------------------------------------------------------------------------- F7
class AbgeschnittenTests(_Ablage):
    def _pruefen(self, pfad: Path):
        werkzeug = self.t / "UFS2Tool.exe"
        werkzeug.write_bytes(b"x")
        p = FfpkgValidator(str(werkzeug))
        p._run_tool = lambda *_a: (0, "clean")                              # so antwortet UFS2Tool bei fehlendem Ende
        return p.validate(str(pfad))

    def test_eine_gekuerzte_datei_wird_beanstandet_eine_ganze_nie(self) -> None:
        from ps5_validator.utils import ffpkg_support as ffs
        for nr, profil in enumerate((ffs.primary_newfs_profile(), ffs.compatibility_newfs_profile())):
            pfad = self.t / ("a%d.ffpkg" % nr)
            for groesse in (1, 65536, 700001):
                us.planen([("eboot.bin", groesse, lambda n=groesse: iter([bytes(n)]))], (),
                          profil=us.profil_aus_newfs(profil)).schreiben(str(pfad))
                self.assertEqual("OK", self._pruefen(pfad).status, (nr, groesse))
            with open(pfad, "r+b") as fh:
                fh.truncate(pfad.stat().st_size - 65536)
            erg = self._pruefen(pfad)
            self.assertEqual("CORRUPTED", erg.status)
            self.assertIn("abgeschnitten", " ".join(erg.errors))

    def test_uebersetzt(self) -> None:
        for sprache in SPRACHEN:
            text = i18n.translate(sprache, "validator.ffpkg_abgeschnitten")
            self.assertNotEqual("validator.ffpkg_abgeschnitten", text)
            self.assertIn("{soll}", text)
            self.assertIn("{ist}", text)


# ------------------------------------------------------------------------------------------------------------- F8
class StichprobeTests(unittest.TestCase):
    def test_jeder_block_stimmt_steht_nur_im_zweig_der_vollpruefung(self) -> None:
        """Beide Wege (Umwandlung und Fenster "Asset-Pack"): im selben Zweig wie ``ampr_zstd.pruefung_voll``."""
        baum = ast.parse(Path(APP.__file__).read_text(encoding="utf-8"))
        gefunden = 0
        for name in ("_ampr_zstdpakete_bauen", "_asset_pack_zstd_in_ordner"):
            methode = next(k for k in ast.walk(baum) if isinstance(k, ast.FunctionDef) and k.name == name)
            for wenn in (k for k in ast.walk(methode) if isinstance(k, ast.If)):
                sonst = "".join(ast.dump(z) for z in wenn.orelse)
                if "ampr_zstd.pruefung_voll" in sonst:
                    self.assertIn("ampr_pack.geprueft", sonst, name)
                    gefunden += 1
            self.assertEqual(1, ast.dump(methode).count("'ampr_pack.geprueft'"), name)
        self.assertEqual(2, gefunden)


# ------------------------------------------------------------------------------------------------------------- F9
class ZielInDerQuelleTests(_Ablage):
    def _einzeln(self, ziel: Path, fmt: str, mode: str = "pack_folder") -> "list[str]":
        g = self.gui()
        g._get_runtime_temp_dir = lambda anlegen=True: str(self.t)
        g._fruehere_einbauten = lambda _s: []
        g._vorab_befunde = lambda *_a: ([], [])
        ziel.mkdir(parents=True, exist_ok=True)
        fehler, _w = g._run_preflight_checks(mode, str(self.spiel()), str(ziel), fmt)
        return [f for f in fehler if "preflight.ziel_in_quelle" in f]

    def test_der_einzellauf_startet_nicht(self) -> None:
        for fmt in ("exfat", "ffpfs", "ffpfsc", "ffpkg"):
            self.assertEqual(1, len(self._einzeln(self.t / "Spiel" / "aus", fmt)), fmt)
        self.assertEqual(1, len(self._einzeln(self.t / "Spiel", "pkg", "universal_convert")))
        for ziel in (self.t, self.t / "Spiel2", self.t / "Ziel"):
            self.assertEqual([], self._einzeln(ziel, "exfat"), ziel)
        self.assertEqual([], self._einzeln(self.t / "Spiel" / "aus", "folder"), "prueft _ordner_einbau_sicherung")

    def test_die_sammelkonvertierung_ueberspringt_nur_dieses_spiel(self) -> None:
        eins, zwei = self.spiel(ordner="A"), self.spiel(ordner="B")
        ziel = eins / "aus"
        ziel.mkdir()
        umgewandelt: list = []

        def umwandeln(_art, _fmt, src, dst):
            umgewandelt.append(os.path.basename(src))
            app.task_final_output_path = os.path.join(dst, "x.ffpfsc")
            return True

        import tkinter as tk
        try:
            wurzel = tk._default_root or tk.Tk()
        except tk.TclError:
            self.skipTest("Keine Anzeige verfuegbar")
        wurzel.withdraw()
        app = GUI(wurzel)
        app._current_language = "de"
        app.is_running, app.root = True, None
        log: list = []
        app._batch_sources = [str(eins), str(zwei)]
        with mock.patch.multiple(app, _get_runtime_temp_dir=lambda anlegen=True: str(self.t),
                                 _get_selected_target_type=lambda *_a: "ffpfsc", _batch_spiel_zeigen=mock.DEFAULT,
                                 _batch_cover_vorladen=mock.DEFAULT, _append_to_log=lambda text, *a, **k: log.append(str(text)),
                                 _quellbericht_schreiben=mock.DEFAULT, _conversion_block_reason=lambda *a, **k: "",
                                 _batch_ueberschreiben_klaeren=lambda *a, **k: True, _batch_arbeitskopien_raeumen=mock.DEFAULT,
                                 _verify_output_artifact=lambda *a, **k: {"ok": True, "detail": "ok"},
                                 _execute_conversion_by_type=umwandeln):
            ok = app._run_flexible_conversion("batch_convert", str(eins), str(ziel))
        self.assertFalse(ok)
        self.assertEqual(["B"], umgewandelt)
        self.assertEqual([False, True], [e["ok"] for e in app.task_batch_results])
        self.assertIn(str(ziel), app.task_batch_results[0]["detail"])


# ------------------------------------------------------------------------------------------------------------- F10
class RuecklesezeileTests(unittest.TestCase):
    def test_jeder_aufruf_nennt_das_format(self) -> None:
        aufrufe = [k for k in ast.walk(ast.parse(Path(APP.__file__).read_text(encoding="utf-8")))
                   if isinstance(k, ast.Call) and k.args and getattr(k.args[0], "value", None) == "log.exfat_ruecklesen_ok"]
        self.assertEqual(2, len(aufrufe))
        formate = [ast.unparse(next(s.value for s in k.keywords if s.arg == "format")) for k in aufrufe]
        self.assertIn("'exFAT'", formate)
        self.assertTrue(any(".ffpkg" in f and ".ffpfs" in f and ".ffpfsc" in f for f in formate), formate)
        for sprache in SPRACHEN:
            self.assertNotIn("exFAT", i18n.STRINGS["log.exfat_ruecklesen_ok"][sprache])


class WerkzeugnamenTests(unittest.TestCase):
    def test_die_meldung_nennt_kein_werkzeug_das_gar_nicht_laeuft(self) -> None:
        """Beide Texte gelten fuer mehrere Wege: .ffpfs ist kein exFAT, und eine .ffpkg mit Umlauten entpackt der eigene Leser."""
        for schluessel, fremd in (("log.exfat_strom_namen", "exfat"), ("ffpkg.extract_fortschritt", "ufs2tool"),
                                  ("ffpkg.extract_fortschritt_offen", "ufs2tool")):
            for sprache, text in i18n.STRINGS[schluessel].items():
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    self.assertNotIn(fremd, text.lower())


class SprachenTests(unittest.TestCase):
    def test_die_neuen_texte_gibt_es_in_allen_sprachen_mit_denselben_platzhaltern(self) -> None:
        import string
        for schluessel in ("ffpkg.profil_umlaute", "ffpkg.extract_umlaute", "pkgquelle.namen_geblieben", "preflight.ziel_in_quelle",
                           "batch.ziel_in_quelle", "validator.ffpkg_abgeschnitten"):
            felder = {s: {f for _a, f, _b, _c in string.Formatter().parse(i18n.STRINGS[schluessel][s]) if f} for s in SPRACHEN}
            self.assertEqual(1, len({frozenset(f) for f in felder.values()}), felder)


if __name__ == "__main__":
    unittest.main()
