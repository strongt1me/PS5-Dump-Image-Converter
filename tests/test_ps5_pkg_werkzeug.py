# -*- coding: utf-8 -*-
"""Die Huelle um ``ffpfsc-pkg-tool`` (``utils/ps5_pkg_werkzeug.py``) und die Hilfen des Fensters (seit v1.9.71).

Am echten Werkzeug gemessen (09.10.2026, ein 939-MB-PS5-Paket): ``list-inner`` 4 s, voller Entpack 53 s und
``extract-inner --members`` mit allen Dateien 52 s - 118 von 118 Dateien, alle SHA-256 gleich, nur der zweite Weg
meldet den Fortschritt je Datei. Ein echter Lauf gehoert nicht in die Testreihe (kein Paket im Projekt); die
Huelle wird mit einem Ersatz fuer ``laufen`` geprueft, und ``laufen`` selbst mit dem Python-Interpreter als
Stellvertreter des Werkzeugs.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from ps5_validator.ui import ps5_pkg_fenster as fz   # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz   # noqa: E402


def _info(**kw) -> "wz.PaketInfo":
    vorgabe = dict(pfad=os.path.join("Spiele", "Spiel.pkg"), groesse=int(1.5 * 1024 ** 3), typ="FullDebug",
                   content_id="EP6665-PPSA16709_00-AOH0000000000000", title_id="PPSA16709", titel="Asterix & Obelix: Heroes",
                   param={"contentVersion": "01.000.000", "conceptId": "10008371"})
    vorgabe.update(kw)
    return wz.PaketInfo(**vorgabe)


class OrtTests(unittest.TestCase):

    def test_die_plattformordner(self) -> None:
        for plattform, maschine, soll in (("win32", "AMD64", "win-x64"), ("linux", "x86_64", "linux-x64"),
                                          ("darwin", "arm64", "osx-arm64"), ("darwin", "x86_64", "osx-x64")):
            with self.subTest(plattform=plattform, maschine=maschine):
                with mock.patch.object(wz.sys, "platform", plattform), \
                        mock.patch.object(wz.platform, "machine", return_value=maschine):
                    self.assertEqual(soll, wz.unterordner())

    def test_werkzeug_suchen_findet_den_bau_der_plattform(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            name = "ffpfsc-pkg-tool.exe" if sys.platform == "win32" else "ffpfsc-pkg-tool"
            ordner = Path(t) / wz.ORDNER / wz.unterordner()
            ordner.mkdir(parents=True)
            (ordner / name).write_bytes(b"x")
            self.assertEqual(str(ordner / name), wz.werkzeug_suchen(["/gibt/es/nicht", t]))
            self.assertEqual("", wz.werkzeug_suchen(["/gibt/es/nicht"]))
            self.assertEqual("", wz.werkzeug_suchen([]))

    @unittest.skipUnless(sys.platform in ("win32", "linux", "darwin"), "keine bekannte Plattform")
    def test_der_bau_dieser_plattform_liegt_im_projekt(self) -> None:
        pfad = wz.werkzeug_suchen([str(PROJEKT)])
        self.assertTrue(pfad, "PS5-PKG-Tool/%s fehlt" % wz.unterordner())
        ordner = Path(pfad).parent
        for datei in ("ffpfsc-pkg-tool.dll", "LibProsperoPkg.dll", "LibOrbisPkg.dll", "BCnEncoder.dll",
                      "CommunityToolkit.HighPerformance.dll", "Magick.NET-Q8-AnyCPU.dll", "Magick.NET.Core.dll"):
            self.assertTrue((ordner / datei).is_file(), datei)
        natives = [d for d in ordner.iterdir() if d.name.lower().startswith("magick.native")]
        self.assertTrue(natives, "Magick.Native fehlt - ohne sie bekommt ein Paket kein icon0.dds")

    def test_alle_vier_plattformen_sind_gebaut(self) -> None:
        for rid in ("win-x64", "linux-x64", "osx-arm64", "osx-x64"):
            with self.subTest(rid=rid):
                ordner = PROJEKT / wz.ORDNER / rid
                self.assertTrue((ordner / "ffpfsc-pkg-tool.dll").is_file())
                self.assertTrue(any(d.name.lower().startswith("magick.native") for d in ordner.iterdir()))

    def test_lizenz_und_quelle_liegen_bei(self) -> None:
        wurzel = PROJEKT / wz.ORDNER
        self.assertIn("GNU GENERAL PUBLIC LICENSE", (wurzel / "LICENSE").read_text(encoding="utf-8")[:200])
        self.assertTrue((wurzel / "src" / "ffpfsc-pkg-tool" / "Program.cs").is_file())
        self.assertTrue((wurzel / "src" / "ffpfsc-pkg-tool" / "PkgTool.csproj").is_file())
        projekt = (wurzel / "src" / "ffpfsc-pkg-tool" / "PkgTool.csproj").read_text(encoding="utf-8")
        self.assertIn("<TargetFramework>net10.0</TargetFramework>", projekt)
        self.assertIn("<SelfContained>false</SelfContained>", projekt)


class LaufenTests(unittest.TestCase):
    """``laufen`` mit dem Python-Interpreter als Werkzeug."""

    def test_zeilen_rueckgabewert_und_fortschritt_mit_wagenruecklauf(self) -> None:
        code = "import sys; sys.stdout.write('a\\r[####] 50% extract (x)\\rfertig\\n'); sys.exit(3)"
        zeilen: list[str] = []
        rc, aus = wz.laufen(sys.executable, ["-c", code], zeile=zeilen.append)
        self.assertEqual(3, rc)
        self.assertEqual(["a", "[####] 50% extract (x)", "fertig"], zeilen)
        self.assertIn("fertig", aus)

    def test_der_abbruch_beendet_den_prozess(self) -> None:
        code = "import sys, time; print('los', flush=True); time.sleep(60)"
        gesehen = []
        start = time.time()
        rc, _aus = wz.laufen(sys.executable, ["-c", code], zeile=gesehen.append, abbruch=lambda: bool(gesehen))
        self.assertEqual(-1, rc)
        self.assertLess(time.time() - start, 30)

    def test_ein_fehlendes_werkzeug_gibt_eine_meldung(self) -> None:
        with self.assertRaises(wz.Fehler):
            wz.laufen(os.path.join(tempfile.gettempdir(), "gibt-es-bestimmt-nicht.exe"), [])

    def test_der_abbruch_wirkt_auch_wenn_das_werkzeug_schweigt(self) -> None:
        """Gemessen 03.11.2026: ``read`` blockierte, solange das Werkzeug nichts schrieb - ABBRECHEN wirkte erst nach
        Sekunden, beim Programmende gar nicht. Gegenprobe: Ohne den Abbruch laeuft derselbe Prozess weiter."""
        code = "import time; time.sleep(60)"
        abbrechen = threading.Event()
        threading.Timer(0.5, abbrechen.set).start()
        start = time.time()
        rc, _aus = wz.laufen(sys.executable, ["-c", code], abbruch=abbrechen.is_set)
        self.assertEqual(-1, rc)
        self.assertLess(time.time() - start, 10)
        self.assertEqual(0, wz.laufende())

    def test_das_lesende_der_ausgabeleitung_ist_nach_jedem_lauf_geschlossen(self) -> None:
        """Gemessen 16.11.2026: ``laufen`` schloss das Lesende der Leitung nie - jeder Aufruf hinterliess eine
        ResourceWarning "unclosed file" (so beim Lesen eines Abbilds mit Dump Forge), bis die Speicherbereinigung kam.
        Geprueft werden das normale Ende und der Abbruch."""
        echte = wz.subprocess.Popen
        prozesse: list = []

        def merken(*args, **kwargs):
            prozess = echte(*args, **kwargs)
            if args and args[0] and args[0][0] == sys.executable:
                prozesse.append(prozess)
            return prozess

        gesehen: list[str] = []
        with mock.patch.object(wz.subprocess, "Popen", side_effect=merken):
            wz.laufen(sys.executable, ["-c", "print('x')"])
            wz.laufen(sys.executable, ["-c", "import time; print('los', flush=True); time.sleep(60)"],
                      zeile=gesehen.append, abbruch=lambda: bool(gesehen))
        self.assertEqual(2, len(prozesse), "beide Laeufe sind erfasst")
        for prozess in prozesse:
            self.assertTrue(prozess.stdout.closed)

    def test_nach_dem_abbruch_startet_kein_werkzeug_mehr(self) -> None:
        with mock.patch.object(wz.subprocess, "Popen") as popen:
            self.assertEqual((-1, ""), wz.laufen("x.exe", ["list-inner", "a.pkg"], abbruch=lambda: True))
        popen.assert_not_called()

    def test_alle_beenden_trifft_den_laufenden_prozess(self) -> None:
        """Das Programmende beendet jedes Werkzeug - auch eines ohne Abbruch-Rueckruf (das Schweigen in ``read``)."""
        ergebnis: dict = {}

        def lauf() -> None:
            ergebnis["rc"] = wz.laufen(sys.executable, ["-c", "import time; time.sleep(60)"])[0]

        faden = threading.Thread(target=lauf, daemon=True)
        faden.start()
        ende = time.time() + 10
        while not wz.laufende() and time.time() < ende:
            time.sleep(0.05)
        self.assertEqual(1, wz.laufende(), "Gegenprobe: der Prozess laeuft")
        self.assertEqual(1, wz.alle_beenden())
        faden.join(15)
        self.assertFalse(faden.is_alive())
        self.assertEqual(0, wz.laufende())
        self.assertNotEqual(0, ergebnis.get("rc"))

    def test_abbruch_beim_lesen_des_inhalts_entpackt_nicht_mehr(self) -> None:
        """Gemessen 03.11.2026: Nach ABBRECHEN waehrend "Paketinhalt wird gelesen" startete das Entpacken trotzdem."""
        gestartet: list = []

        def laufen(werkzeug, argumente, **_kw):
            gestartet.append(argumente[0])
            return 0, "OK"

        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "baum", return_value=[
                {"path": "a", "type": "file", "size": 1}]), mock.patch.object(wz, "laufen", side_effect=laufen):
            with self.assertRaises(wz.Fehler) as fehler:
                wz.extrahieren("werkzeug", "x.pkg", os.path.join(t, "ziel"), abbruch=lambda: True, arbeitsordner=t)
            self.assertEqual("abgebrochen", str(fehler.exception))
            self.assertEqual([], [n for n in os.listdir(t) if n.startswith("ps5conv_teile_")])
        self.assertEqual([], gestartet)
        # Gegenprobe: ohne Abbruch wird entpackt.
        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "baum", return_value=[
                {"path": "a", "type": "file", "size": 1}]), mock.patch.object(wz, "laufen", side_effect=laufen):
            wz.extrahieren("werkzeug", "x.pkg", os.path.join(t, "ziel"), abbruch=lambda: False, arbeitsordner=t)
        self.assertEqual(["extract-inner"], gestartet)


class AuswertungTests(unittest.TestCase):

    def test_json_wird_aus_gemischter_ausgabe_gelesen(self) -> None:
        aus = '[info] los\n{"a": 1, "b": [1, 2]}\nfertig\n'
        self.assertEqual({"a": 1, "b": [1, 2]}, wz._json_aus(aus))

    def test_kein_json_gibt_eine_meldung(self) -> None:
        with self.assertRaises(wz.Fehler):
            wz._json_aus("nur Text")
        with self.assertRaises(wz.Fehler):
            wz._json_aus("{kaputt")

    def test_der_fehlertext_nimmt_die_letzte_fehlerzeile(self) -> None:
        self.assertEqual("[error] FileNotFoundException: package not found",
                         wz._fehlertext("[info] x\n[error] FileNotFoundException: package not found\n"))
        self.assertEqual("nur das", wz._fehlertext("nur das\n"))
        self.assertEqual("kein Text", wz._fehlertext(""))

    def test_titel_aus_param(self) -> None:
        lokal = {"defaultLanguage": "de-DE", "de-DE": {"titleName": "Deutsch"}, "en-US": {"titleName": "English"}}
        self.assertEqual("Deutsch", wz.titel_aus_param({"localizedParameters": dict(lokal)}))
        lokal["defaultLanguage"] = "fr-FR"
        self.assertEqual("English", wz.titel_aus_param({"localizedParameters": dict(lokal)}))
        self.assertEqual("Nur der", wz.titel_aus_param({"localizedParameters": {"ja-JP": {"titleName": " Nur der "}}}))
        self.assertEqual("", wz.titel_aus_param({"localizedParameters": {"en-US": {"titleName": "  "}}}))
        self.assertEqual("", wz.titel_aus_param({}))

    def test_debug_paket_und_version(self) -> None:
        self.assertTrue(_info(typ="FullDebug").debug)
        self.assertFalse(_info(typ="Retail").debug)
        self.assertEqual("01.000.000", _info().version)
        self.assertEqual("", _info(param={}).version)


class HuelleTests(unittest.TestCase):

    def test_lesen_holt_param_und_cover_aus_dem_paket(self) -> None:
        kopf = {"size_bytes": 1000, "package_type": "FullDebug", "content_id": "EP6665-PPSA16709_00-AOH0000000000000",
                "title_id": "PPSA16709", "drm_type": 0}

        def laufen(werkzeug, argumente, **_kw):
            ziel = Path(argumente[2]) / "sce_sys"
            ziel.mkdir(parents=True)
            (ziel / "param.json").write_text(json.dumps({"contentVersion": "01.000.000", "localizedParameters": {
                "defaultLanguage": "en-US", "en-US": {"titleName": "Spiel"}}}), encoding="utf-8")
            (ziel / "icon0.png").write_bytes(b"png")
            self.assertIn("--members", argumente)
            return 0, "OK"

        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "inspect", return_value=kopf), \
                mock.patch.object(wz, "laufen", side_effect=laufen):
            info = wz.lesen("werkzeug", "x.pkg", t)
            self.assertEqual(("PPSA16709", "Spiel", "01.000.000", 1000), (info.title_id, info.titel, info.version, info.groesse))
            self.assertTrue(os.path.isfile(info.icon))

    def test_scheitert_das_herausholen_bleibt_kein_cover_ordner(self) -> None:
        """Vor-Release-Pruefung 14.12.2026: Warf das Werkzeug (Zeitgrenze, Fenster geschlossen), blieb ``ps5conv_pkgcover_*`` mit
        ``teile.txt`` liegen - der Aufrufer bekam ``info.arbeit`` nie zu sehen."""
        kopf = {"size_bytes": 5, "package_type": "FullDebug", "content_id": "C", "title_id": "PPSA00001"}
        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "inspect", return_value=kopf), \
                mock.patch.object(wz, "laufen", side_effect=wz.Fehler("Zeitgrenze")), self.assertRaises(wz.Fehler):
            try:
                wz.lesen("werkzeug", "x.pkg", t)
            finally:
                self.assertEqual([], os.listdir(t))

    def test_lesen_ohne_param_gibt_wenigstens_die_kopfdaten(self) -> None:
        kopf = {"size_bytes": 5, "package_type": "FullDebug", "content_id": "C", "title_id": "PPSA00001"}
        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "inspect", return_value=kopf), \
                mock.patch.object(wz, "laufen", return_value=(1, "[error] kaputt")):
            info = wz.lesen("werkzeug", "x.pkg", t)
            self.assertEqual("PPSA00001", info.title_id)
            self.assertEqual("", info.titel)
            self.assertEqual("", info.icon)

    def test_extrahieren_geht_ueber_members_und_meldet_je_datei(self) -> None:
        eintraege = [{"path": "Media", "type": "dir"}, {"path": "Media/a.dat", "type": "file", "size": 5},
                     {"path": "eboot.bin", "type": "file", "size": 9}]
        aufrufe: list[list[str]] = []
        inhalt: dict = {}

        def laufen(werkzeug, argumente, zeile=None, **_kw):
            aufrufe.append(list(argumente))
            liste = argumente[argumente.index("--members") + 1]
            inhalt["liste"] = Path(liste).read_text(encoding="utf-8").split()
            for p, name in ((50, "Media/a.dat"), (100, "")):
                zeile("[####] %d%% extract%s" % (p, " (%s)" % name if name else ""))
            zeile("[info] sonst")
            return 0, "[####] 100% extract\nOK - extracted 2 file(s) and 1 folder(s) to X\n"

        fortschritt, zeilen = [], []
        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "baum", return_value=eintraege), \
                mock.patch.object(wz, "laufen", side_effect=laufen):
            schluss = wz.extrahieren("werkzeug", "x.pkg", os.path.join(t, "ziel"), zeile=zeilen.append,
                                     fortschritt=lambda p, d: fortschritt.append((p, d)), arbeitsordner=t)
            self.assertEqual(1, len(aufrufe))
            self.assertEqual(["Media", "Media/a.dat", "eboot.bin"], inhalt["liste"])
            self.assertEqual([(50, "Media/a.dat"), (100, "")], fortschritt)
            self.assertEqual(["[info] sonst"], [z for z in zeilen if "Paketinhalt" not in z])
            self.assertEqual(2, len([z for z in zeilen if "Paketinhalt" in z]), "Hinweis vor und nach dem Lesen des Inhalts")
            self.assertTrue(schluss.startswith("OK"))
            self.assertEqual([], [n for n in os.listdir(t) if n.startswith("ps5conv_teile_")], "die Liste wird entfernt")

    # ---- Lebenszeichen waehrend das Werkzeug schweigt (12.10.2026: list-inner 80 s ohne Meldung, Fenster auf 0 %) ----
    @staticmethod
    def _herzschlaege() -> list:
        return [t for t in threading.enumerate() if t.name == "ps5pkg-herzschlag"]

    def _extrahieren_mit(self, laufen, fortschritt, baum_wert=None, **kw):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "_HERZSCHLAG", 0.05), \
                mock.patch.object(wz, "baum", **({"return_value": baum_wert} if baum_wert is not None else {"side_effect": kw.pop("baum")})), \
                mock.patch.object(wz, "laufen", side_effect=laufen):
            return wz.extrahieren("werkzeug", "x.pkg", os.path.join(t, "ziel"), fortschritt=fortschritt, arbeitsordner=t, **kw)

    def test_schweigt_das_werkzeug_kommt_ein_lebenszeichen_mit_dem_letzten_stand(self) -> None:
        def laufen(werkzeug, argumente, zeile=None, **_kw):
            zeile("[####] 30% extract (Media/gross.dat)")
            time.sleep(0.5)
            return 0, "OK - extracted 1 file(s) to X\n"

        meldungen: list = []
        self._extrahieren_mit(laufen, lambda p, d: meldungen.append((p, d)), [{"path": "a", "type": "file", "size": 1}])
        herz = [(p, d) for p, d in meldungen if "·" in d]
        self.assertGreaterEqual(len(herz), 2, meldungen)
        for p, d in herz:
            self.assertEqual(30, p, "der Prozentwert bleibt der des Werkzeugs - nichts wird erfunden")
            self.assertTrue(d.startswith("Media/gross.dat · 0:0"), d)

    def test_das_lebenszeichen_laeuft_schon_beim_lesen_des_inhalts(self) -> None:
        def baum(*_a, **_k):
            time.sleep(0.4)
            return [{"path": "a", "type": "file", "size": 1}]

        meldungen: list = []
        self._extrahieren_mit(lambda *a, **k: (0, "OK - extracted 1 file(s)\n"), lambda p, d: meldungen.append((p, d)),
                              baum=baum)
        herz = [(p, d) for p, d in meldungen if "·" in d]
        self.assertGreaterEqual(len(herz), 2, "waehrend list-inner kommt schon etwas")
        self.assertTrue(all(p == 0 and d.startswith("… · ") for p, d in herz), herz)

    def test_meldet_das_werkzeug_regelmaessig_gibt_es_kein_lebenszeichen(self) -> None:
        def laufen(werkzeug, argumente, zeile=None, **_kw):
            for i in range(8):
                zeile("[####] %d%% extract (a)" % (i * 10))
                time.sleep(0.02)
            return 0, "OK - extracted 1 file(s)\n"

        meldungen: list = []
        self._extrahieren_mit(laufen, lambda p, d: meldungen.append((p, d)), [{"path": "a", "type": "file", "size": 1}])
        self.assertEqual([], [m for m in meldungen if "·" in m[1]])

    def test_der_herzschlag_endet_mit_dem_aufruf_auch_bei_fehlern(self) -> None:
        def laufen(*_a, **_k):
            return 1, "[error] kaputt"

        with self.assertRaises(wz.Fehler):
            self._extrahieren_mit(laufen, lambda p, d: None, [{"path": "a", "type": "file", "size": 1}])
        ende = time.time() + 2
        while self._herzschlaege() and time.time() < ende:
            time.sleep(0.02)
        self.assertEqual([], self._herzschlaege())

    def test_der_herzschlag_endet_auch_wenn_das_lesen_des_inhalts_unerwartet_scheitert(self) -> None:
        def baum(*_a, **_k):
            raise RuntimeError("unerwartet")

        with self.assertRaises(RuntimeError):
            self._extrahieren_mit(lambda *a, **k: (0, "OK"), lambda p, d: None, baum=baum)
        ende = time.time() + 2
        while self._herzschlaege() and time.time() < ende:
            time.sleep(0.02)
        self.assertEqual([], self._herzschlaege())

    def test_ohne_rueckruf_startet_kein_herzschlag(self) -> None:
        gesehen: list = []

        def laufen(*_a, **_k):
            gesehen.append(len(self._herzschlaege()))
            return 0, "OK - extracted 1 file(s)\n"

        ende = time.time() + 2                           # Nachzuegler der Tests davor (schlafen noch) abwarten
        while self._herzschlaege() and time.time() < ende:
            time.sleep(0.02)
        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "baum", return_value=[
                {"path": "a", "type": "file", "size": 1}]), mock.patch.object(wz, "laufen", side_effect=laufen):
            wz.extrahieren("werkzeug", "x.pkg", os.path.join(t, "ziel"), arbeitsordner=t)
        self.assertEqual([0], gesehen)

    def test_scheitert_members_folgt_der_volle_entpack(self) -> None:
        aufrufe: list[list[str]] = []

        def laufen(werkzeug, argumente, **_kw):
            aufrufe.append(list(argumente))
            if "--members" in argumente:
                return 1, "[error] InvalidDataException: kaputt"
            return 0, "OK - extracted 3 file(s) to X\n"

        meldungen: list[str] = []
        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "baum", return_value=[
                {"path": "a", "type": "file", "size": 1}]), mock.patch.object(wz, "laufen", side_effect=laufen):
            schluss = wz.extrahieren("werkzeug", "x.pkg", os.path.join(t, "ziel"), zeile=meldungen.append, arbeitsordner=t)
        self.assertEqual(2, len(aufrufe))
        self.assertNotIn("--members", aufrufe[1])
        self.assertTrue(schluss.startswith("OK"))
        self.assertTrue(any("voller Entpack" in m for m in meldungen))

    def test_ohne_inhaltsliste_folgt_der_volle_entpack(self) -> None:
        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "baum", side_effect=wz.Fehler("kein JSON")), \
                mock.patch.object(wz, "laufen", return_value=(0, "OK - extracted 1 file(s) to X\n")) as lauf:
            wz.extrahieren("werkzeug", "x.pkg", os.path.join(t, "ziel"), arbeitsordner=t)
        self.assertEqual(["extract-inner", "x.pkg", os.path.join(t, "ziel")], lauf.call_args.args[1])

    def test_ein_fehler_ohne_ok_wird_gemeldet(self) -> None:
        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "baum", return_value=[]), \
                mock.patch.object(wz, "laufen", return_value=(2, "[usage] falsch")):
            with self.assertRaises(wz.Fehler):
                wz.extrahieren("werkzeug", "x.pkg", os.path.join(t, "ziel"), arbeitsordner=t)

    def test_abbruch_gibt_abgebrochen(self) -> None:
        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "baum", return_value=[
                {"path": "a", "type": "file", "size": 1}]), mock.patch.object(wz, "laufen", return_value=(-1, "")):
            with self.assertRaises(wz.Fehler) as ctx:
                wz.extrahieren("werkzeug", "x.pkg", os.path.join(t, "ziel"), arbeitsordner=t)
            self.assertEqual("abgebrochen", str(ctx.exception))
            self.assertEqual([], [n for n in os.listdir(t) if n.startswith("ps5conv_teile_")])

    def test_pruefen_liest_die_liste(self) -> None:
        antwort = json.dumps({"pass": 30, "warn": 1, "fail": 2, "results": [{"Check": "x", "Level": "fail", "Message": "m"}]})
        with mock.patch.object(wz, "laufen", return_value=(1, antwort + "\n")):
            erg = wz.pruefen("werkzeug", "x.pkg")
        self.assertEqual((30, 1, 2), (erg["pass"], erg["warn"], erg["fail"]))


CID = "UP8016-PPSA19015_00-0489895718491618"


class OrdnerTests(unittest.TestCase):

    def _spiel(self, wurzel: str, param: dict | None = None, icon: bool = True) -> str:
        ordner = os.path.join(wurzel, "Spiel")
        os.makedirs(os.path.join(ordner, "sce_sys"))
        Path(ordner, "eboot.bin").write_bytes(b"x" * 1000)
        Path(ordner, "Media").mkdir()
        Path(ordner, "Media", "a.dat").write_bytes(b"y" * 3000)
        Path(ordner, "sce_sys", "param.json").write_text(json.dumps(param if param is not None else {
            "titleId": "PPSA19015", "contentId": CID, "contentVersion": "01.003.000",
            "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": "Arcade"}}}), encoding="utf-8-sig")
        if icon:
            Path(ordner, "sce_sys", "icon0.png").write_bytes(b"png")
        return ordner

    def test_ein_spielordner_wird_erkannt(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            self.assertFalse(wz.ordner_ist_spiel(t))
            ordner = self._spiel(t)
            self.assertTrue(wz.ordner_ist_spiel(ordner))

    def test_ordner_lesen_gibt_titel_kennungen_groesse_und_cover_als_kopie(self) -> None:
        meldungen: list[str] = []
        with tempfile.TemporaryDirectory() as t:
            ordner = self._spiel(t)
            info = wz.ordner_lesen(ordner, t, melden=meldungen.append)
            self.assertTrue(info.ist_ordner)
            self.assertEqual(("Arcade", "PPSA19015", CID), (info.titel, info.title_id, info.content_id))
            self.assertEqual(1000 + 3000 + len(Path(ordner, "sce_sys", "param.json").read_bytes()) + 3, info.groesse)
            self.assertEqual("01.003.000", info.version)
            self.assertTrue(os.path.isfile(info.icon))
            self.assertNotEqual(os.path.dirname(info.icon), os.path.join(ordner, "sce_sys"), "das Cover ist eine Kopie")
            self.assertTrue(info.arbeit and info.arbeit != ordner and os.path.isdir(info.arbeit))
            self.assertEqual(info.arbeit, os.path.dirname(info.icon))
            self.assertTrue(any("Dateien" in m for m in meldungen), "die Groessenbestimmung meldet sich")

    def test_ohne_cover_gibt_es_keinen_arbeitsordner(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            info = wz.ordner_lesen(self._spiel(t, icon=False), t)
            self.assertEqual(("", ""), (info.icon, info.arbeit))

    # ---------------- die Groesse getrennt vom Lesen (Meldung des Nutzers 18.11.2026) ----------------
    # Ghost of Yotei (84.218 Dateien, 150,75 GB) brauchte 348 s fuer das Zaehlen - bis dahin zeigte Seite 7 das Spiel nicht.
    def test_ohne_groesse_sind_titel_und_cover_sofort_da_und_nichts_wird_gezaehlt(self) -> None:
        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "ordner_groesse") as zaehlen:
            info = wz.ordner_lesen(self._spiel(t), t, groesse=False)
            zaehlen.assert_not_called()
            self.assertEqual(("Arcade", "PPSA19015"), (info.titel, info.title_id))
            self.assertTrue(info.icon and os.path.isfile(info.icon))
            self.assertEqual((0, True), (info.groesse, info.groesse_offen))

    def test_mit_groesse_bleibt_alles_wie_es_war(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            info = wz.ordner_lesen(self._spiel(t), t)
            self.assertGreater(info.groesse, 4000)
            self.assertFalse(info.groesse_offen)

    def test_die_groessenzaehlung_meldet_zwischenstaende(self) -> None:
        stande: list[int] = []
        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "GROESSE_MELDESCHRITT", 2):
            ordner = os.path.join(t, "viele")
            os.makedirs(ordner)
            for i in range(7):
                Path(ordner, "d%d.bin" % i).write_bytes(b"x" * 10)
            summe = wz.ordner_groesse(ordner, fortschritt=stande.append)
        self.assertEqual(70, summe)
        self.assertEqual([2, 4, 6], stande, "alle 2 Dateien ein Zwischenstand")

    def test_ohne_fortschrittsrueckruf_zaehlt_ordner_groesse_wie_vorher(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(4000 + len(Path(self._spiel(t), "sce_sys", "param.json").read_bytes()) + 3,
                             wz.ordner_groesse(os.path.join(t, "Spiel")))

    def test_ohne_lesbare_param_json_gibt_es_eine_meldung(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            ordner = self._spiel(t)
            Path(ordner, "sce_sys", "param.json").write_text("{kaputt", encoding="utf-8")
            with self.assertRaises(wz.Fehler):
                wz.ordner_lesen(ordner, t)
            Path(ordner, "sce_sys", "param.json").write_text("[1, 2]", encoding="utf-8")
            with self.assertRaises(wz.Fehler):
                wz.ordner_lesen(ordner, t)


class UmgebungTests(unittest.TestCase):

    def test_die_umgebung_setzt_tmp_temp_und_tmpdir_nur_mit_temp_ordner(self) -> None:
        mit = wz._umgebung("D:\\Arbeit")
        for name in ("TMP", "TEMP", "TMPDIR"):
            self.assertEqual("D:\\Arbeit", mit[name])
        ohne = wz._umgebung()
        self.assertEqual(os.environ.get("TMP"), ohne.get("TMP"))
        self.assertEqual(os.environ.get("TMPDIR"), ohne.get("TMPDIR"))

    def test_das_werkzeug_geht_sparsam_mit_dem_arbeitsspeicher_um(self) -> None:
        """Forenmeldung 22.12.2026 ("mein PC geht in die Knie"): Mit mehreren Faeden belegt ``extract-inner --members`` ohne diese Vorgaben 1,4 bis
        2,4 GB, mit ihnen 0,8 GB; am Stueck (der Ausweg ohne ``--members``) 2,9 bis 4,6 gegen 1,4 bis 1,6 GB."""
        with mock.patch.dict(os.environ):
            for name in ("DOTNET_GCConserveMemory", "DOTNET_gcConcurrent", "DOTNET_GCHeapHardLimit"):
                os.environ.pop(name, None)
            env = wz._umgebung()
            self.assertEqual(("9", "0", "0"), (env["DOTNET_GCConserveMemory"], env["DOTNET_gcConcurrent"], env["DOTNET_gcServer"]))
            self.assertNotIn("DOTNET_GCHeapHardLimit", env, "eine feste Grenze liess das Werkzeug mit OutOfMemoryException abbrechen")
            os.environ["DOTNET_GCConserveMemory"] = "5"
            # Windows schreibt die Namen in ``dict(os.environ)`` gross; der eigene Wert darf nicht noch einmal daneben stehen.
            werte = [wert for name, wert in wz._umgebung().items() if name.upper() == "DOTNET_GCCONSERVEMEMORY"]
            self.assertEqual(["5"], werte, "eine eigene Vorgabe des Anwenders bleibt")


class NachrangigTests(unittest.TestCase):
    """Ein langes Entpacken laesst anderen Programmen den Vortritt - gemessen an einem echten Kindprozess."""

    _FRAGE = ("import os, sys\n"
              "if sys.platform == 'win32':\n"
              "    import ctypes\n"
              "    k = ctypes.WinDLL('kernel32'); k.GetCurrentProcess.restype = ctypes.c_void_p; k.GetPriorityClass.argtypes = [ctypes.c_void_p]\n"
              "    print('P', hex(k.GetPriorityClass(k.GetCurrentProcess())))\n"
              "else:\n"
              "    import time; time.sleep(0.6)\n"
              "    print('P', os.getpriority(os.PRIO_PROCESS, 0))\n")

    def _prioritaet(self, **mehr) -> str:
        rc, aus = wz.laufen(sys.executable, ["-c", self._FRAGE], **mehr)
        self.assertEqual(0, rc, aus)
        return next(z for z in aus.splitlines() if z.startswith("P "))[2:]

    def test_nur_ein_nachrangiger_lauf_hat_niedrigere_prioritaet(self) -> None:
        normal, nachrangig = self._prioritaet(), self._prioritaet(nachrangig=True)
        self.assertNotEqual(normal, nachrangig)
        if sys.platform == "win32":
            self.assertEqual("0x4000", nachrangig, "BELOW_NORMAL_PRIORITY_CLASS")

    @unittest.skipUnless(sys.platform == "win32", "nur Windows")
    def test_die_flaggen_des_aufrufers_bleiben(self) -> None:
        extra = {"creationflags": 0x08000000}
        with mock.patch.object(wz.subprocess, "Popen", side_effect=OSError("nicht gestartet")) as popen, self.assertRaises(wz.Fehler):
            wz.laufen("x.exe", ["extract-inner"], popen_extra=extra, nachrangig=True)
        self.assertEqual(0x08000000 | 0x4000, popen.call_args.kwargs["creationflags"])
        self.assertEqual({"creationflags": 0x08000000}, extra, "die Vorgabe des Aufrufers wird nicht veraendert")

    def test_das_entpacken_laeuft_nachrangig_das_lesen_nicht(self) -> None:
        laeufe: "list[tuple[str, bool]]" = []

        def laufen(_werkzeug, argumente, **mehr):
            laeufe.append((argumente[0], bool(mehr.get("nachrangig"))))
            if argumente[0] == "list-inner":
                return 0, '{"entries": [{"path": "eboot.bin", "type": "file", "size": 3}]}'
            return (0, "OK - extracted 1 file(s)\n") if "--members" not in argumente else (1, "[error] nein\n")

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(wz, "laufen", side_effect=laufen):
            wz.extrahieren("x", "a.pkg", os.path.join(tmp, "ziel"), arbeitsordner=tmp)
        self.assertEqual([("list-inner", False), ("extract-inner", True), ("extract-inner", True)], laeufe)


class FensterHilfenTests(unittest.TestCase):

    def test_firmware_text(self) -> None:
        self.assertEqual("9.00", fz.firmware_text("0x0900000000000000"))
        self.assertEqual("7.02", fz.firmware_text("0x0702000000000000"))
        self.assertEqual("10.20", fz.firmware_text("0x1020000000000000"))
        self.assertEqual("", fz.firmware_text(""))
        self.assertEqual("", fz.firmware_text(0))
        self.assertEqual("abc", fz.firmware_text("abc"))

    def test_sauberer_name_und_anzeigename(self) -> None:
        self.assertEqual("A b c d", fz.sauberer_name('A:b/c?d'))
        self.assertEqual("Asterix & Obelix Heroes", fz.sauberer_name("Asterix & Obelix Heroes."))
        self.assertEqual("Asterix & Obelix Heroes [PPSA16709]", fz.anzeigename(_info(titel="Asterix & Obelix: Heroes")))
        self.assertEqual("Spiel [PPSA16709]", fz.anzeigename(_info(titel="")))
        self.assertEqual("Spiel PPSA16709", fz.anzeigename(_info(titel="Spiel PPSA16709")))

    def test_die_suche(self) -> None:
        info = _info()
        for suche, soll in (("", True), ("asterix", True), ("ASTERIX heroes", True), ("asterix zelda", False),
                            ("-zelda", True), ("-asterix", False), ("titel:obelix", True), ("titel:ppsa", False),
                            ("id:ppsa16709", True), ("id:ep6665", True), ("id:ppsa1", True), ("id:ppsa2", False),
                            ("größe:>1GB", True), ("groesse:>2GB", False), ("größe:<2GB", True),
                            ("größe:>=1,5GB", True), ("size:<500MB", False), ("asterix -zelda größe:>1GB", True),
                            ("-", True)):
            with self.subTest(suche=suche):
                self.assertEqual(soll, fz.suche_passt(info, suche))

    def test_die_suche_fw_sdk_und_oder(self) -> None:
        info_fw = _info(param={"contentVersion": "01.000.000", "requiredSystemSoftwareVersion": "0x0900000000000000",
                               "sdkVersion": "0x0700000000000000"})
        for suche, soll in (
            ("fw:>8.00", True), ("fw:>10.00", False), ("fw:9.00", True), ("fw:>=9.00", True), ("fw:<9.00", False),
            ("fw:<=9.00", True), ("firmware:>8", True), ("firmware:10.00", False),
            ("sdk:<8.00", True), ("sdk:>=7.00", True), ("sdk:>7.00", False), ("sdk:>=8", False),
            ("Asterix | Zelda", True), ("Zelda | Mario", False), ("zelda | asterix", True),
            ("titel:zelda | titel:obelix", True), ("titel:zelda | titel:batman", False),
            ("fw:>8 | fw:>10", True),
        ):
            with self.subTest(suche=suche):
                self.assertEqual(soll, fz.suche_passt(info_fw, suche))

    def test_die_uebersicht_hat_alle_zeilen(self) -> None:
        t = lambda k, **kw: k   # noqa: E731 - die Schluessel genuegen
        param = {"contentVersion": "01.000.000", "masterVersion": "01.00", "conceptId": "10008371",
                 "requiredSystemSoftwareVersion": "0x0900000000000000", "sdkVersion": "0x0700000000000000",
                 "applicationCategoryType": 0, "applicationDrmType": "upgradable", "contentBadgeType": 1,
                 "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": "X"}}}
        zeilen = dict(fz.uebersicht(_info(param=param), t, lambda n: "%d B" % n))
        self.assertEqual(14, len(zeilen))
        self.assertEqual("9.00", zeilen["ps5pkg.prop_firmware"])
        self.assertEqual("7.00", zeilen["ps5pkg.prop_sdk"])
        self.assertEqual("Spiel", zeilen["ps5pkg.prop_category"])
        self.assertEqual("en-US", zeilen["ps5pkg.prop_language"])
        self.assertEqual("10008371", zeilen["ps5pkg.prop_concept"])
        leer = dict(fz.uebersicht(_info(param={}, titel=""), t, lambda n: "x"))
        self.assertEqual("-", leer["ps5pkg.prop_concept"])



class AnzeigeTests(unittest.TestCase):
    """14.10.2026 (LEGO Batman, 31,8 GB): Die Anzeige stand minutenlang auf 0 %, das Protokoll war "Bahnhof"
    ("[info] extract-inner (members) E:\\...pkg -> ...LEGO\ufffd BatmanT ...")."""

    def test_der_fortschritt_laeuft_nur_vorwaerts_und_nennt_menge_und_dateien(self) -> None:
        """Zweiter Befund 14.10.2026: Die Anzeige sprang vor und zurueck - die Groesse der gerade geschriebenen Datei
        meldet Windows schon vor dem Schreiben voll. Der Wert ist jetzt der des Werkzeugs, nur vorwaerts."""
        gross = 100 * 1024 * 1024
        eintraege = [{"path": "fertig.dat", "type": "file", "size": gross},
                     {"path": "laeuft.dat", "type": "file", "size": gross}]

        def laufen(werkzeug, argumente, zeile=None, **_kw):
            ziel = argumente[2]
            with open(os.path.join(ziel, "fertig.dat"), "wb") as d:
                d.truncate(gross)
            with open(os.path.join(ziel, "laeuft.dat"), "wb") as d:
                d.truncate(gross)                          # vorab volle Groesse wie unter Windows
            for z in ("[####] 50% extract (laeuft.dat)", "[####] 49% extract (laeuft.dat)",
                      "[####] 60% extract (laeuft.dat)"):
                zeile(z)
            time.sleep(0.3)
            return 0, "OK - extracted 2 file(s) to X\n"

        meldungen: list = []
        with tempfile.TemporaryDirectory() as t, mock.patch.object(wz, "_HERZSCHLAG", 0.1), \
                mock.patch.object(wz, "baum", return_value=eintraege), mock.patch.object(wz, "laufen", side_effect=laufen):
            os.makedirs(os.path.join(t, "ziel"))
            wz.extrahieren("werkzeug", "x.pkg", os.path.join(t, "ziel"), arbeitsordner=t,
                           fortschritt=lambda pz, d: meldungen.append((pz, d)))
        werte = [pz for pz, _d in meldungen]
        self.assertEqual(werte, sorted(werte), "nie zurueck: %s" % werte)
        self.assertEqual(60, werte[-1], "kein erfundener Wert ueber dem des Werkzeugs")
        letzte = meldungen[-1][1]
        self.assertIn("120 MB / 200 MB", letzte, "die Menge folgt dem Prozentwert")
        self.assertIn("1/2", letzte, "die laufende Datei zaehlt nicht als fertig, obwohl sie schon voll gross ist")

    def test_die_ausgabe_wird_auch_in_der_oem_codeseite_gelesen(self) -> None:
        self.assertEqual("LEGO\u00ae", wz._dekodieren("LEGO\u00ae".encode("utf-8")))
        if sys.platform == "win32":
            import ctypes
            codeseite = "cp%d" % ctypes.windll.kernel32.GetOEMCP()
            self.assertEqual("LEGO\u00ae", wz._dekodieren("LEGO\u00ae".encode(codeseite)))

    def test_menge_kurz(self) -> None:
        self.assertEqual("31.8 GB", wz.menge_kurz(int(31.8 * 1024 ** 3)))
        self.assertEqual("420 MB", wz.menge_kurz(420 * 1024 ** 2))

    def test_die_werkzeugzeilen_stehen_in_worten_im_protokoll(self) -> None:
        texte = {"ps5pkg.log_extracting_files": "Entpacke {anzahl} Dateien", "ps5pkg.log_contents_read": "{anzahl} in {sekunden}",
                 "ps5pkg.log_extracted": "fertig {anzahl}", "ps5pkg.log_reading_contents": "lese",
                 "ps5pkg.log_extracting_all": "alles", "ps5pkg.log_whole_extract": "am Stueck"}

        class Attrappe:
            _LESBAR = fz.PS5PkgFenster._LESBAR if hasattr(fz, "PS5PkgFenster") else None

            def t(self, schluessel, **werte):
                return texte[schluessel].format(**werte)

        klasse = next(k for k in vars(fz).values() if isinstance(k, type) and hasattr(k, "_LESBAR"))
        a = Attrappe()
        a._LESBAR = klasse._LESBAR
        lesbar = lambda z: klasse._lesbar(a, z)   # noqa: E731
        self.assertEqual("Entpacke 215 Dateien", lesbar(
            "[info] extract-inner (members)  E:\\x.pkg -> C:\\t\\LEGO\ufffd BatmanT  (215 member(s))"))
        self.assertEqual("215 in 3", lesbar("[info] Paketinhalt gelesen: 215 Eintraege in 3 s"))
        self.assertEqual("fertig 215", lesbar("OK \u2014 extracted 215 file(s) and 3 folder(s) to C:\\t"))
        self.assertEqual("lese", lesbar("[info] Paketinhalt wird gelesen - bei einem grossen Paket ..."))
        self.assertEqual("etwas anderes", lesbar("[info] etwas anderes"), "nur die Kennung faellt weg")
        self.assertEqual("[warn] bleibt", lesbar("[warn] bleibt"))


class PlayGoTests(unittest.TestCase):
    """Tests fuer playgo_erklaert_ordner, _playgo_merkmal_in, _playgo_in_baumtext und playgo_erklaert_archiv."""

    def _ordner_mit(self, *pfade: str) -> str:
        tmp = tempfile.mkdtemp()
        for p in pfade:
            datei = os.path.join(tmp, *p.split("/"))
            os.makedirs(os.path.dirname(datei), exist_ok=True)
            open(datei, "wb").close()
        return tmp

    def test_erklaert_ordner_findet_scenario_json(self) -> None:
        tmp = self._ordner_mit("sce_sys/playgo-scenario.json")
        self.assertEqual("sce_sys/playgo-scenario.json", wz.playgo_erklaert_ordner(tmp))

    def test_erklaert_ordner_findet_chunk_dat(self) -> None:
        tmp = self._ordner_mit("sce_sys/playgo-chunk.dat")
        self.assertEqual("sce_sys/playgo-chunk.dat", wz.playgo_erklaert_ordner(tmp))

    def test_erklaert_ordner_ohne_playgo_gibt_leer(self) -> None:
        tmp = self._ordner_mit("sce_sys/param.json", "app0/eboot.bin")
        self.assertEqual("", wz.playgo_erklaert_ordner(tmp))

    def test_playgo_merkmal_in_findet_normierten_pfad(self) -> None:
        pfade = ["/app0/eboot.bin", "/sce_sys/playgo-scenario.json", "/sce_sys/param.json"]
        self.assertEqual("sce_sys/playgo-scenario.json", wz._playgo_merkmal_in(pfade))

    def test_playgo_merkmal_in_gibt_leer_wenn_fehlt(self) -> None:
        pfade = ["/app0/eboot.bin", "/sce_sys/param.json"]
        self.assertEqual("", wz._playgo_merkmal_in(pfade))

    def test_playgo_in_baumtext_findet_dateinamen(self) -> None:
        ausgabe = "MkPFS 1.1.0\n/\n|-- sce_sys\n|   |-- param.json\n|   `-- playgo-chunk.dat\n`-- app0\n"
        self.assertEqual("sce_sys/playgo-chunk.dat", wz._playgo_in_baumtext(ausgabe))

    def test_playgo_in_baumtext_gibt_leer_wenn_kein_merkmal(self) -> None:
        ausgabe = "MkPFS 1.1.0\n/\n|-- sce_sys\n|   `-- param.json\n`-- app0\n"
        self.assertEqual("", wz._playgo_in_baumtext(ausgabe))

    def test_erklaert_archiv_pkg_ohne_werkzeug_gibt_leer(self) -> None:
        self.assertEqual("", wz.playgo_erklaert_archiv("spiel.pkg", werkzeug=""))

    def test_erklaert_archiv_pkg_mit_fehlendem_werkzeugpfad_gibt_leer(self) -> None:
        self.assertEqual("", wz.playgo_erklaert_archiv("spiel.pkg", werkzeug="/nicht/vorhanden.exe"))

    def test_erklaert_archiv_unbekannte_erweiterung_gibt_leer(self) -> None:
        self.assertEqual("", wz.playgo_erklaert_archiv("spiel.xyz", werkzeug="x.exe", wurzeln=["."]))

    def test_erklaert_archiv_ffpfsc_ohne_wurzeln_gibt_leer(self) -> None:
        self.assertEqual("", wz.playgo_erklaert_archiv("spiel.ffpfsc", wurzeln=None))

    def test_playgo_in_ffpkg_findet_dateinamen_als_bytes(self) -> None:
        import tempfile
        tmp = tempfile.NamedTemporaryFile(suffix=".ffpkg", delete=False)
        try:
            tmp.write(b"\x00" * 1024 + b"playgo-scenario.json" + b"\x00" * 512)
            tmp.close()
            self.assertEqual("sce_sys/playgo-scenario.json", wz._playgo_in_ffpkg(tmp.name))
        finally:
            os.unlink(tmp.name)

    def test_playgo_in_ffpkg_gibt_leer_wenn_kein_merkmal(self) -> None:
        import tempfile
        tmp = tempfile.NamedTemporaryFile(suffix=".ffpkg", delete=False)
        try:
            tmp.write(b"\x00" * 4096 + b"param.json" + b"\x00" * 512)
            tmp.close()
            self.assertEqual("", wz._playgo_in_ffpkg(tmp.name))
        finally:
            os.unlink(tmp.name)

    def test_erklaert_archiv_ffpkg_mit_playgo_bytes(self) -> None:
        import tempfile
        tmp = tempfile.NamedTemporaryFile(suffix=".ffpkg", delete=False)
        try:
            tmp.write(b"\x00" * 2048 + b"playgo-chunk.dat" + b"\x00" * 512)
            tmp.close()
            self.assertEqual("sce_sys/playgo-chunk.dat", wz.playgo_erklaert_archiv(tmp.name))
        finally:
            os.unlink(tmp.name)


class KeinSchwarzesFensterTests(unittest.TestCase):
    """Gemeldet 31.10.2026: Beim Laden eines PS5-Pakets oeffneten sich drei bis vier schwarze Konsolenfenster."""

    @unittest.skipUnless(sys.platform == "win32", "nur Windows")
    def test_laufen_ohne_popen_extra_startet_ohne_konsolenfenster(self) -> None:
        import subprocess
        with mock.patch.object(wz.subprocess, "Popen", side_effect=OSError("nicht gestartet")) as popen:
            with self.assertRaises(wz.Fehler):
                wz.laufen("x.exe", ["list-inner", "a.pkg"])
        self.assertEqual(subprocess.CREATE_NO_WINDOW, popen.call_args.kwargs.get("creationflags"))


if __name__ == "__main__":
    unittest.main()
