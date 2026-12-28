# -*- coding: utf-8 -*-
""""13. Orbit-Play-PS5" in der Ansicht KONSOLE (12.12.2026, Nutzerwunsch).

Orbit Play (saawant12) ist Remote Play ohne PSN-Anmeldung: ein Helfer auf der PS5 (liegt in ``helloworld/`` bei) und eine
Desktop-App (liegt nicht bei). Bewacht wird:

* ``utils/orbit_play.py`` - Fassung aus dem Dateinamen, Vertrauenscode aus ``trust-code.txt`` (gegen eine FTP-Attrappe, die
  wie ftpsrv jeden Fehler mit 550 meldet), Suche und Start der App je System;
* die Zeile in "Konsole & Payloads" (Port 34179, startbar) - der Nutzer wollte den Payload dort sehen;
* die Seite rechts: wie die anderen Seiten in Zelle (1, 1) und dehnbar - "so gross wie beim Prospero Manager";
* nach dem Senden ein Hinweis, dass man auf der PS5 die App "Orbit Play" oeffnet, um den Code zu sehen (Nutzer 12.12.2026);
* die vereinfachte Seite (Nutzer 12.12.2026: "Es braucht gar nicht alle knoepfe"): Download-Liste je System statt der
  Freigabeseite - geladen wird die Fassung des Helfers, geprueft gegen ``release.json``, eingerichtet und gestartet; die
  Anleitung als eigene HTML-Seite in der Sprache der Oberflaeche.

Ins Netz und an eine Konsole geht kein Test.
"""
from __future__ import annotations

import ftplib
import hashlib
import io
import json
import os
import shutil
import subprocess
import zipfile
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

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("orbit_play")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import konsole_dienste as kd       # noqa: E402
from ps5_validator.utils import orbit_play as op            # noqa: E402
from ps5_validator.utils.i18n import STRINGS, SUPPORTED_LANGUAGES  # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

KLASSE = APP.PS5ConverterGUI


class _FtpAttrappe:
    """Antwortet wie ftpsrv: SIZE nur fuer vorhandene Dateien, jeder Fehler als 550."""

    def __init__(self, dateien: dict) -> None:
        self.dateien = dateien
        self.gelesen: list = []

    def size(self, pfad: str) -> int:
        if pfad not in self.dateien:
            raise ftplib.error_perm("550 No such file")
        return len(self.dateien[pfad])

    def retrbinary(self, befehl: str, rueckruf, blocksize: int = 8192) -> str:
        pfad = befehl.split(" ", 1)[1]
        if pfad not in self.dateien:
            raise ftplib.error_perm("550 No such file")
        daten = self.dateien[pfad]
        for start in range(0, len(daten), 1000):
            rueckruf(daten[start:start + 1000])
            self.gelesen.append(len(daten[start:start + 1000]))
        return "226 Transfer complete"

    def quit(self) -> None:
        pass


class ModulTests(unittest.TestCase):

    def test_fassung_aus_dem_dateinamen(self) -> None:
        self.assertEqual("0.8.1", op.fassung_aus_datei(r"C:\x\helloworld\orbit-play-ps5_v0.8.1.elf"))
        self.assertEqual("0.10.0", op.fassung_aus_datei("orbit-play-ps5_v0.10.0.elf"))
        self.assertEqual("", op.fassung_aus_datei("orbit-play.elf"))

    def test_vertrauenscode_in_allen_schreibweisen(self) -> None:
        for text in ("482915", "482915\n", "  482 915\r\n", "482-915"):
            with self.subTest(text=text):
                self.assertEqual("482915", op.vertrauenscode_aus_text(text))
        for text in ("", "kein code", "12345", "1234567"):
            with self.subTest(text=text):
                self.assertEqual("", op.vertrauenscode_aus_text(text))

    def test_vertrauenscode_lesen(self) -> None:
        ftp = _FtpAttrappe({op.VERTRAUENSCODE_PFAD: b"735019\n"})
        self.assertEqual("735019", op.vertrauenscode_lesen(ftp))
        self.assertIsNone(op.vertrauenscode_lesen(_FtpAttrappe({})), "keine Datei = der Helfer lief noch nie")
        self.assertEqual("", op.vertrauenscode_lesen(_FtpAttrappe({op.VERTRAUENSCODE_PFAD: b"leer"})))

    def test_eine_grosse_datei_wird_trotzdem_ganz_gelesen(self) -> None:
        """Nie teilweise laden (legt ftpsrv lahm) - behalten wird nur der Anfang."""
        daten = b"123456\n" + b"x" * 20000
        ftp = _FtpAttrappe({op.VERTRAUENSCODE_PFAD: daten})
        self.assertEqual("123456", op.vertrauenscode_lesen(ftp))
        self.assertEqual(len(daten), sum(ftp.gelesen))

    def test_ein_lesefehler_bei_vorhandener_datei_ist_kein_fehlt(self) -> None:
        ftp = _FtpAttrappe({op.VERTRAUENSCODE_PFAD: b"123456"})
        ftp.retrbinary = mock.Mock(side_effect=ftplib.error_perm("550 EIO"))
        with self.assertRaises(ftplib.error_perm):
            op.vertrauenscode_lesen(ftp)

    def test_app_finden_unter_windows(self) -> None:
        with tempfile.TemporaryDirectory() as wurzel:
            lokal = os.path.join(wurzel, "Local")
            appdata = os.path.join(wurzel, "Roaming")
            umgebung = {"LOCALAPPDATA": lokal, "APPDATA": appdata}
            self.assertEqual("", op.app_finden(system="win32", umgebung=umgebung, heim=wurzel))
            exe = os.path.join(lokal, "Programs", "Orbit Play", "OrbitPlay.exe")
            os.makedirs(os.path.dirname(exe))
            Path(exe).write_bytes(b"MZ")
            self.assertEqual(exe, op.app_finden(system="win32", umgebung=umgebung, heim=wurzel))
            # Die Verknuepfung des Setups im Startmenue kommt zuerst.
            lnk = os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", "Orbit Play.lnk")
            os.makedirs(os.path.dirname(lnk))
            Path(lnk).write_bytes(b"L")
            self.assertEqual(lnk, op.app_finden(system="win32", umgebung=umgebung, heim=wurzel))
            # Der gemerkte Pfad gewinnt, solange es ihn gibt.
            eigen = os.path.join(wurzel, "zip", "OrbitPlay.exe")
            os.makedirs(os.path.dirname(eigen))
            Path(eigen).write_bytes(b"MZ")
            self.assertEqual(eigen, op.app_finden(eigen, system="win32", umgebung=umgebung, heim=wurzel))
            self.assertEqual(lnk, op.app_finden(eigen + ".weg", system="win32", umgebung=umgebung, heim=wurzel))

    def test_app_finden_unter_linux_nimmt_die_neueste_appimage(self) -> None:
        with tempfile.TemporaryDirectory() as heim:
            ordner = os.path.join(heim, "Downloads")
            os.makedirs(ordner)
            alt = os.path.join(ordner, "OrbitPlay-0.7.0-linux-x64.AppImage")
            neu = os.path.join(ordner, "OrbitPlay-0.8.1-linux-x64.AppImage")
            for pfad, zeit in ((alt, 1000), (neu, 2000)):
                Path(pfad).write_bytes(b"\x7fELF")
                os.utime(pfad, (zeit, zeit))
            self.assertEqual(neu, op.app_finden(system="linux", umgebung={}, heim=heim))

    def test_startbefehl_je_system(self) -> None:
        self.assertEqual(("datei", ["C:/a/OrbitPlay.exe"]), op.startbefehl("C:/a/OrbitPlay.exe", "win32"))
        self.assertEqual(("befehl", ["open", "/Applications/Orbit Play.app"]),
                         op.startbefehl("/Applications/Orbit Play.app", "darwin"))
        self.assertEqual(("befehl", ["/h/OrbitPlay.AppImage"]), op.startbefehl("/h/OrbitPlay.AppImage", "linux"))

    def test_app_tauglich(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            exe = os.path.join(ordner, "OrbitPlay.exe")
            txt = os.path.join(ordner, "liesmich.txt")
            Path(exe).write_bytes(b"MZ")
            Path(txt).write_bytes(b"x")
            self.assertTrue(op.app_tauglich(exe, "win32"))
            self.assertFalse(op.app_tauglich(txt, "win32"))
            self.assertFalse(op.app_tauglich(exe + ".weg", "win32"))
            self.assertFalse(op.app_tauglich(exe, "darwin"), "auf dem Mac nur ein .app-Buendel")

    def test_kindumgebung_ohne_bibliothekspfade_des_baus(self) -> None:
        umgebung = op.kindumgebung({"LD_LIBRARY_PATH": "/tmp/_MEI", "LD_LIBRARY_PATH_ORIG": "/usr/lib", "X": "1"})
        self.assertEqual("/usr/lib", umgebung["LD_LIBRARY_PATH"])
        self.assertNotIn("LD_LIBRARY_PATH_ORIG", umgebung)
        self.assertEqual("1", umgebung["X"])


def _zip(eintraege: dict) -> bytes:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as archiv:
        for name, inhalt in eintraege.items():
            archiv.writestr(name, inhalt)
    return puffer.getvalue()


def _release_json(fassung: str, dateien: dict) -> bytes:
    return json.dumps({"product": "Orbit Play", "version": fassung, "artifacts": [
        {"file": name, "bytes": len(inhalt), "sha256": hashlib.sha256(inhalt).hexdigest()}
        for name, inhalt in dateien.items()]}).encode("utf-8")


class DownloadModulTests(unittest.TestCase):
    """Nutzerwunsch 12.12.2026: die passende Datei in einer Liste anklicken, der Rest geschieht von selbst."""

    def test_angebote_je_system(self) -> None:
        self.assertEqual(["windows_portable", "windows_setup"], [a.schluessel for a in op.angebote("win32")])
        self.assertEqual(["macos_arm64"], [a.schluessel for a in op.angebote("darwin", "arm64")])
        self.assertEqual("linux_x64", op.angebote("linux", "x86_64")[0].schluessel)
        self.assertEqual("linux_arm64", op.angebote("linux", "aarch64")[0].schluessel)

    def test_intel_mac_bekommt_keinen_eintrag(self) -> None:
        """Nutzer 12.12.2026: Den Eintrag fuer Apple Silicon nicht auf einem Intel-Mac anbieten - die App liefe dort nicht."""
        intel = lambda *a, **k: mock.Mock(stdout="0\n")          # noqa: E731
        ohne_schluessel = mock.Mock(side_effect=OSError("sysctl: unknown oid"))
        self.assertEqual([], op.angebote("darwin", "x86_64", ausfuehren=intel))
        self.assertEqual([], op.angebote("darwin", "x86_64", ausfuehren=ohne_schluessel))

    def test_unter_rosetta_zaehlt_die_hardware(self) -> None:
        """Die x86_64-Fassung dieses Programms meldet unter Rosetta x86_64 - sysctl sagt, dass es ein Apple-Silicon-Mac ist."""
        rosetta = mock.Mock(return_value=mock.Mock(stdout="1\n"))
        self.assertEqual(["macos_arm64"], [a.schluessel for a in op.angebote("darwin", "x86_64", ausfuehren=rosetta)])
        self.assertEqual(["sysctl", "-n", "hw.optional.arm64"], rosetta.call_args[0][0])
        nie = mock.Mock()
        self.assertTrue(op.apple_silicon("arm64", ausfuehren=nie))
        nie.assert_not_called()

    def test_namen_wie_in_der_freigabe_0_8_1(self) -> None:
        namen = {a.datei("0.8.1") for a in op.ANGEBOTE}
        self.assertEqual({"OrbitPlay-0.8.1-windows-x64.zip", "OrbitPlay-0.8.1-windows-x64-setup.exe",
                          "OrbitPlay-0.8.1-linux-x64.AppImage", "OrbitPlay-0.8.1-linux-arm64.AppImage",
                          "OrbitPlay-0.8.1-macos-arm64.dmg"}, namen)

    def test_adresse_nur_bei_den_freigaben_des_autors(self) -> None:
        adresse = op.anhang_adresse("0.8.1", "release.json")
        self.assertEqual("https://github.com/saawant12/orbit-play-ps5/releases/download/v0.8.1/release.json", adresse)
        self.assertEqual(adresse, op.adresse_pruefen(adresse))
        for falsch in ("https://example.org/x.zip", "https://github.com/andere/orbit-play-ps5/releases/download/v1/x"):
            with self.subTest(adresse=falsch), self.assertRaises(op.programm_update.LadeFehler):
                op.adresse_pruefen(falsch)
        for fassung, datei in (("0.8.1", "../x"), ("0.8.1/../..", "x"), ("", "x")):
            with self.subTest(fassung=fassung, datei=datei), self.assertRaises(ValueError):
                op.anhang_adresse(fassung, datei)

    def test_anhaenge_aus_release_json(self) -> None:
        roh = _release_json("0.8.1", {"OrbitPlay-0.8.1-windows-x64.zip": b"zip"})
        anhaenge = op.anhaenge_lesen(roh, "0.8.1")
        anhang = anhaenge["OrbitPlay-0.8.1-windows-x64.zip"]
        self.assertEqual(3, anhang.groesse)
        self.assertEqual(hashlib.sha256(b"zip").hexdigest(), anhang.sha256)
        self.assertTrue(anhang.adresse.endswith("/v0.8.1/OrbitPlay-0.8.1-windows-x64.zip"))
        self.assertEqual({}, op.anhaenge_lesen(roh, "0.9.0"), "App und Helfer muessen dieselbe Fassung haben")
        self.assertEqual({}, op.anhaenge_lesen(b"kein json", "0.8.1"))
        kaputt = json.dumps({"version": "0.8.1", "artifacts": [
            {"file": "a.zip", "bytes": 3, "sha256": "zu-kurz"}, {"file": "../b.zip", "bytes": 3, "sha256": "0" * 64},
            {"file": "c.zip", "bytes": True, "sha256": "0" * 64}, {"file": "d.zip", "bytes": 3, "sha256": "0" * 64}]})
        self.assertEqual(["d.zip"], list(op.anhaenge_lesen(kaputt, "0.8.1")))

    def test_zip_entpacken_findet_die_exe_und_ersetzt_eine_alte_kopie(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            zip_pfad = os.path.join(ordner, "a.zip")
            Path(zip_pfad).write_bytes(_zip({"Orbit Play/OrbitPlay.exe": b"MZ", "Orbit Play/res/x.dat": b"1"}))
            ziel = os.path.join(ordner, "0.8.1")
            os.makedirs(os.path.join(ziel, "alt"))
            exe = op.zip_entpacken(zip_pfad, ziel)
            self.assertEqual(os.path.join(ziel, "Orbit Play", "OrbitPlay.exe"), exe)
            self.assertTrue(os.path.isfile(exe))
            self.assertFalse(os.path.exists(os.path.join(ziel, "alt")))
            self.assertFalse(os.path.exists(ziel + ".neu"))

    def test_entpacken_und_dmg_melden_ihren_fortschritt(self) -> None:
        """Volllauf 13.12.2026: Das Einrichten (gemessen 23-28 s fuer die ZIP 0.8.1) lief ohne jede Anzeige."""
        stand: list = []
        with tempfile.TemporaryDirectory() as ordner:
            zip_pfad = os.path.join(ordner, "a.zip")
            Path(zip_pfad).write_bytes(_zip({"Orbit Play/OrbitPlay.exe": b"MZ" * 10, "Orbit Play/res/x.dat": b"1" * 30}))
            op.zip_entpacken(zip_pfad, os.path.join(ordner, "0.8.1"), fortschritt=lambda e, g: stand.append((e, g)))
        self.assertEqual(50, stand[-1][0])
        self.assertTrue(all(g == 50 for _e, g in stand))
        self.assertEqual(sorted(stand), stand, "der Stand waechst nur")

        schritte: list = []

        def _ausfuehren(befehl, **_kw):
            if befehl[:2] == ["hdiutil", "attach"]:
                os.makedirs(os.path.join(befehl[befehl.index("-mountpoint") + 1], "Orbit Play.app"))
            elif befehl[0] == "ditto":
                shutil.copytree(befehl[1], befehl[2])
            elif befehl[:2] == ["hdiutil", "detach"]:
                shutil.rmtree(os.path.join(befehl[2], "Orbit Play.app"))

        with tempfile.TemporaryDirectory() as ordner:
            op.dmg_einrichten(os.path.join(ordner, "x.dmg"), os.path.join(ordner, "Applications"), ausfuehren=_ausfuehren,
                              fortschritt=lambda s, g: schritte.append((s, g)))
        self.assertEqual([(1, 3), (2, 3), (3, 3)], schritte)

    def test_zip_mit_ausbruch_oder_ohne_exe_hinterlaesst_nichts(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            ziel = os.path.join(ordner, "0.8.1")
            for name, eintraege, fehler in (("ausbruch.zip", {"../boese.exe": b"x", "OrbitPlay.exe": b"MZ"}, ValueError),
                                            ("leer.zip", {"liesmich.txt": b"x"}, FileNotFoundError)):
                with self.subTest(zip=name):
                    pfad = os.path.join(ordner, name)
                    Path(pfad).write_bytes(_zip(eintraege))
                    with self.assertRaises(fehler):
                        op.zip_entpacken(pfad, ziel)
                    self.assertFalse(os.path.exists(ziel))
                    self.assertFalse(os.path.exists(ziel + ".neu"))
            self.assertFalse(os.path.exists(os.path.join(ordner, "boese.exe")))

    def test_dmg_einrichten_kopiert_das_buendel_und_haengt_aus(self) -> None:
        aufrufe: list = []

        def _ausfuehren(befehl, **_kw):
            aufrufe.append(befehl[:2])
            if befehl[:2] == ["hdiutil", "attach"]:
                os.makedirs(os.path.join(befehl[befehl.index("-mountpoint") + 1], "Orbit Play.app", "Contents"))
            elif befehl[0] == "ditto":
                shutil.copytree(befehl[1], befehl[2])
            elif befehl[:2] == ["hdiutil", "detach"]:
                shutil.rmtree(os.path.join(befehl[2], "Orbit Play.app"))

        with tempfile.TemporaryDirectory() as ordner:
            programme = os.path.join(ordner, "Applications")
            os.makedirs(os.path.join(programme, "Orbit Play.app", "alt"))
            ziel = op.dmg_einrichten(os.path.join(ordner, "x.dmg"), programme, ausfuehren=_ausfuehren)
            self.assertEqual(os.path.join(programme, "Orbit Play.app"), ziel)
            self.assertTrue(os.path.isdir(os.path.join(ziel, "Contents")))
            self.assertFalse(os.path.exists(os.path.join(ziel, "alt")), "die alte Kopie wird ersetzt")
        self.assertEqual([["hdiutil", "attach"], ["ditto", aufrufe[1][1]], ["hdiutil", "detach"]], aufrufe)

    def test_eine_laufende_kopie_bleibt_ganz(self) -> None:
        """Vor-Release-Pruefung 14.12.2026: Das Loeschen vor dem Tausch scheiterte an der gesperrten ``OrbitPlay.exe`` mittendrin -
        die halbe App war weg. Jetzt wird umbenannt; verweigert Windows das (``PermissionError``), fehlt nichts."""
        with tempfile.TemporaryDirectory() as ordner:
            zip_pfad = os.path.join(ordner, "a.zip")
            Path(zip_pfad).write_bytes(_zip({"Orbit Play/OrbitPlay.exe": b"MZ-neu"}))
            ziel = os.path.join(ordner, "0.8.1")
            os.makedirs(os.path.join(ziel, "Orbit Play", "res"))
            Path(ziel, "Orbit Play", "OrbitPlay.exe").write_bytes(b"MZ-alt")
            Path(ziel, "Orbit Play", "res", "x.dat").write_bytes(b"1")
            echtes_replace = os.replace

            def _gesperrt(quelle, nach):
                if os.path.normcase(os.path.abspath(quelle)) == os.path.normcase(os.path.abspath(ziel)):
                    raise PermissionError(32, "Datei wird verwendet")
                return echtes_replace(quelle, nach)

            with mock.patch.object(op.os, "replace", side_effect=_gesperrt), self.assertRaises(PermissionError):
                op.zip_entpacken(zip_pfad, ziel)
            self.assertEqual(b"MZ-alt", Path(ziel, "Orbit Play", "OrbitPlay.exe").read_bytes())
            self.assertTrue(Path(ziel, "Orbit Play", "res", "x.dat").is_file(), "nichts von der alten Kopie fehlt")
            self.assertEqual(["0.8.1", "a.zip"], sorted(os.listdir(ordner)), "kein .neu, kein .alt")

    def test_scheitert_der_tausch_kommt_die_alte_kopie_zurueck(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            neu, ziel = os.path.join(ordner, "neu"), os.path.join(ordner, "ziel")
            os.makedirs(neu)
            os.makedirs(ziel)
            Path(ziel, "alt.txt").write_bytes(b"1")
            echtes_replace = os.replace

            def _zweiter_scheitert(quelle, nach):
                if quelle == neu:
                    raise OSError(28, "Platte voll")
                return echtes_replace(quelle, nach)

            with mock.patch.object(op.os, "replace", side_effect=_zweiter_scheitert), self.assertRaises(OSError):
                op.tauschen(neu, ziel)
            self.assertTrue(Path(ziel, "alt.txt").is_file())
            self.assertEqual(["neu", "ziel"], sorted(os.listdir(ordner)))
            Path(ordner, "ziel.alt").mkdir()                 # ein Rest vom letzten Mal blockiert nicht
            op.tauschen(neu, ziel)
            self.assertEqual([], os.listdir(ziel))
            self.assertEqual(["ziel", "ziel.alt"], sorted(os.listdir(ordner)))

    def test_dmg_mit_gescheitertem_kopieren_behaelt_die_alte_app(self) -> None:
        """Vor-Release-Pruefung 14.12.2026: Die alte ``Orbit Play.app`` wurde vor ``ditto`` geloescht - scheiterte das Kopieren,
        war keine App mehr da."""
        import subprocess

        def _ausfuehren(befehl, **_kw):
            if befehl[:2] == ["hdiutil", "attach"]:
                os.makedirs(os.path.join(befehl[befehl.index("-mountpoint") + 1], "Orbit Play.app", "Contents"))
            elif befehl[0] == "ditto":
                os.makedirs(befehl[2])                          # halb kopiert, dann voll
                raise subprocess.CalledProcessError(1, befehl)
            elif befehl[:2] == ["hdiutil", "detach"]:
                shutil.rmtree(os.path.join(befehl[2], "Orbit Play.app"))

        with tempfile.TemporaryDirectory() as ordner:
            programme = os.path.join(ordner, "Applications")
            os.makedirs(os.path.join(programme, "Orbit Play.app", "alt"))
            with self.assertRaises(subprocess.CalledProcessError):
                op.dmg_einrichten(os.path.join(ordner, "x.dmg"), programme, ausfuehren=_ausfuehren)
            self.assertTrue(os.path.isdir(os.path.join(programme, "Orbit Play.app", "alt")))
            self.assertEqual(["Orbit Play.app"], os.listdir(programme), "kein halbes .neu")

    def test_fassung_der_gefundenen_app(self) -> None:
        import plistlib
        portabel = os.path.join("C:" + os.sep, "Programs", "Orbit Play Portable", "0.7.2", "Orbit Play", "OrbitPlay.exe")
        self.assertEqual("0.7.2", op.app_fassung(portabel))
        self.assertEqual("0.8.1", op.app_fassung("/home/a/Applications/OrbitPlay-0.8.1-linux-x64.AppImage"))
        self.assertEqual("", op.app_fassung(os.path.join("C:" + os.sep, "Programs", "Orbit Play", "Orbit Play", "OrbitPlay.exe")),
                         "ein Setup verraet die Fassung nicht")
        self.assertEqual("", op.app_fassung(""))
        with tempfile.TemporaryDirectory() as ordner:
            buendel = os.path.join(ordner, "Orbit Play.app")
            os.makedirs(os.path.join(buendel, "Contents"))
            self.assertEqual("", op.app_fassung(buendel), "ohne Info.plist keine Fassung")
            with open(os.path.join(buendel, "Contents", "Info.plist"), "wb") as datei:
                plistlib.dump({"CFBundleShortVersionString": "0.8.0"}, datei)
            self.assertEqual("0.8.0", op.app_fassung(buendel))
            # Abschlusspruefung 14.12.2026: Eine abgeschnittene XML-plist wirft ExpatError (kein ValueError), eine Liste als Wurzel
            # AttributeError - beides brach den Aufbau der Seite ab.
            for kaputt in (b'<?xml version="1.0"?><plist version="1.0"><dict><key>CFBundle',
                           b'<?xml version="1.0"?><plist version="1.0"><array><string>0.8.0</string></array></plist>'):
                Path(buendel, "Contents", "Info.plist").write_bytes(kaputt)
                self.assertEqual("", op.app_fassung(buendel), kaputt[-30:])

    def test_halbe_downloads_werden_weggeraeumt(self) -> None:
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b, \
                mock.patch.object(op, "download_ordner", return_value=a):
            for pfad in (os.path.join(a, "OrbitPlay-0.8.1-windows-x64.zip.part"), os.path.join(b, "OrbitPlay-0.8.1-linux-x64.AppImage.part"),
                         os.path.join(b, "anderes.part"), os.path.join(b, "OrbitPlay-0.8.1-linux-x64.AppImage")):
                Path(pfad).write_bytes(b"x")
                alt = time.time() - op.PART_RUHE - 60
                os.utime(pfad, (alt, alt))
            self.assertEqual(2, len(op.reste_aufraeumen(a, b, os.path.join(a, "gibt-es-nicht"))))
            self.assertEqual([], os.listdir(a))
            self.assertEqual(["OrbitPlay-0.8.1-linux-x64.AppImage", "anderes.part"], sorted(os.listdir(b)))

    def test_ein_laufender_download_ausserhalb_der_ablage_bleibt(self) -> None:
        """Gesamtpruefung 15.12.2026: In ``~/Applications`` legt auch ein Browser seinen laufenden Download als ``<name>.part`` an -
        dort geht eine ``.part`` erst nach PART_RUHE ohne Aenderung. Im eigenen Ablageordner sofort."""
        with tempfile.TemporaryDirectory() as ablage, tempfile.TemporaryDirectory() as programme, \
                mock.patch.object(op, "download_ordner", return_value=ablage):
            eigen = os.path.join(ablage, "OrbitPlay-0.8.1-windows-x64.zip.part")
            browser = os.path.join(programme, "OrbitPlay-0.8.1-linux-x64.AppImage.part")
            Path(eigen).write_bytes(b"x")
            Path(browser).write_bytes(b"x")
            self.assertEqual([eigen], op.reste_aufraeumen(ablage, programme))
            self.assertTrue(os.path.isfile(browser), "ein frischer Download eines Browsers bleibt")

    def test_eine_liegen_gebliebene_alte_kopie_geht_beim_naechsten_mal(self) -> None:
        """Schlusspruefung 15.12.2026: Liess sich die alte Kopie nach dem Tausch nicht ganz loeschen (Virenscanner), blieb sie still
        liegen - je rund 600 MB, beim naechsten Mal kam ``.alt2`` dazu. Jetzt geht sie gemeldet, sobald die neue daneben vollstaendig
        dasteht; ohne neue daneben ist sie die einzige Kopie (TauschFehler) und bleibt."""
        with tempfile.TemporaryDirectory() as a:
            Path(a, "0.8.1", "Orbit Play").mkdir(parents=True)
            Path(a, "0.8.1", "Orbit Play", "OrbitPlay.exe").write_bytes(b"MZ")
            Path(a, "0.8.1.alt", "Orbit Play").mkdir(parents=True)
            Path(a, "0.8.1.alt2").mkdir()
            Path(a, "Orbit Play.app", "Contents", "MacOS").mkdir(parents=True)
            Path(a, "Orbit Play.app.alt", "Contents").mkdir(parents=True)
            Path(a, "0.8.2.alt", "Orbit Play").mkdir(parents=True)        # die neue 0.8.2 fehlt: einzige Kopie
            Path(a, "0.8.2.alt", "Orbit Play", "OrbitPlay.exe").write_bytes(b"MZ")
            Path(a, "0.8.3", "Orbit Play").mkdir(parents=True)             # neue ohne EXE: nicht vollstaendig
            Path(a, "0.8.3.alt").mkdir()
            Path(a, "Sicherung.alt").mkdir()                               # kein Name des Programms
            # Laeuft aus der alten Kopie noch etwas, bleibt sie diesmal
            with mock.patch.object(op, "_laeuft_daraus", return_value=True):
                self.assertEqual([], op.reste_aufraeumen(a))
            gemeldet: list = []
            geloescht = op.reste_aufraeumen(a, melde=lambda p: gemeldet.append(("rest", p)),
                                            melde_alt=lambda p: gemeldet.append(("alt", os.path.basename(p))))
            weg = ["0.8.1.alt", "0.8.1.alt2", "Orbit Play.app.alt"]
            self.assertEqual(weg, sorted(os.path.basename(p) for p in geloescht))
            self.assertEqual(sorted(("alt", n) for n in weg), sorted(gemeldet))
            self.assertEqual(["0.8.1", "0.8.2.alt", "0.8.3", "0.8.3.alt", "Orbit Play.app", "Sicherung.alt"], sorted(os.listdir(a)))
            # Ohne melde_alt meldet melde - nie still
            Path(a, "0.8.1.alt").mkdir()
            gemeldet.clear()
            op.reste_aufraeumen(a, melde=lambda p: gemeldet.append(os.path.basename(p)))
            self.assertEqual(["0.8.1.alt"], gemeldet)

    def test_ein_fehler_beim_melden_haelt_das_aufraeumen_nicht_auf(self) -> None:
        """Gesamtpruefung 15.12.2026: Der Rueckruf der Seite warf TypeError - der Ordner blieb, jedes Laden scheiterte daran."""
        with tempfile.TemporaryDirectory() as a:
            os.makedirs(os.path.join(a, "0.8.1.neu", "Orbit Play"))

            def _kaputt(_pfad):
                raise TypeError("unerwartetes Schluesselwort")

            self.assertEqual(1, len(op.reste_aufraeumen(a, melde=_kaputt)))
            self.assertEqual([], os.listdir(a))

    def test_ein_nicht_loeschbarer_rest_blockiert_das_entpacken_nicht(self) -> None:
        """Gesamtpruefung 15.12.2026: Liess sich ``0.8.1.neu`` nicht loeschen (Explorer-Fenster darin), scheiterte os.makedirs jedes
        Mal (WinError 183). Jetzt bekommt der neue Ordner einen freien Namen; den Rest raeumt reste_aufraeumen sichtbar weg."""
        with tempfile.TemporaryDirectory() as ordner:
            zip_pfad = os.path.join(ordner, "a.zip")
            Path(zip_pfad).write_bytes(_zip({"Orbit Play/OrbitPlay.exe": b"MZ"}))
            ziel = os.path.join(ordner, "0.8.1")
            os.makedirs(os.path.join(ziel + ".neu", "gesperrt"))
            with mock.patch.object(op.shutil, "rmtree"):
                exe = op.zip_entpacken(zip_pfad, ziel)
            self.assertEqual(os.path.join(ziel, "Orbit Play", "OrbitPlay.exe"), exe)
            self.assertTrue(os.path.isdir(os.path.join(ziel + ".neu", "gesperrt")), "der Rest wird hier nicht still geloescht")

    def test_alte_und_verworfene_kopie_werden_vor_dem_loeschen_gemeldet(self) -> None:
        """Gesamtpruefung 15.12.2026: Beide Loeschungen dauern bei 2.210 Dateien Sekunden - die Seite stand dabei auf "100 %"."""
        with tempfile.TemporaryDirectory() as ordner:
            zip_pfad = os.path.join(ordner, "a.zip")
            Path(zip_pfad).write_bytes(_zip({"Orbit Play/OrbitPlay.exe": b"MZ-neu"}))
            ziel = os.path.join(ordner, "0.8.1")
            os.makedirs(os.path.join(ziel, "Orbit Play"))
            Path(ziel, "Orbit Play", "OrbitPlay.exe").write_bytes(b"MZ-alt")
            alt, neu = [], []

            def _laeuft() -> None:
                raise op.LaeuftNoch()

            with self.assertRaises(op.LaeuftNoch):
                op.zip_entpacken(zip_pfad, ziel, vor_dem_tausch=_laeuft, melde_alt=alt.append, melde_neu=neu.append)
            self.assertEqual(([], [ziel + ".neu"]), (alt, neu))
            self.assertFalse(os.path.exists(ziel + ".neu"))
            neu.clear()
            op.zip_entpacken(zip_pfad, ziel, melde_alt=alt.append, melde_neu=neu.append)
            self.assertEqual(([ziel + ".alt"], []), (alt, neu))
            self.assertEqual(["0.8.1", "a.zip"], sorted(os.listdir(ordner)))

    @unittest.skipUnless(os.name == "nt", "gemessen nur unter Windows")
    def test_der_tausch_laesst_eine_laufende_kopie_stehen(self) -> None:
        """Gesamtpruefung 15.12.2026: Sagt app_laeuft "nein" (tasklist gescheitert, Zeitgrenze) oder startet Orbit Play zwischen
        Frage und Tausch, wurde der Ordner der laufenden EXE umbenannt und geloescht. Jetzt prueft der Tausch die EXE im
        umbenannten Ordner selbst. Echte laufende EXE: eine Kopie von PING.EXE, unsichtbar gestartet."""
        with tempfile.TemporaryDirectory() as ordner:
            ziel, neu = os.path.join(ordner, "0.8.1"), os.path.join(ordner, "0.8.1.neu")
            os.makedirs(os.path.join(ziel, "Orbit Play"))
            os.makedirs(os.path.join(neu, "Orbit Play"))
            exe = os.path.join(ziel, "Orbit Play", "OrbitPlay.exe")
            shutil.copy2(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "PING.EXE"), exe)
            Path(neu, "Orbit Play", "OrbitPlay.exe").write_bytes(b"MZ-neu")
            prozess = subprocess.Popen([exe, "-n", "30", "127.0.0.1"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            try:
                time.sleep(0.5)
                self.assertIsNone(prozess.poll(), "die Kopie laeuft")
                gemeldet: list = []
                with self.assertRaises(op.LaeuftNoch):
                    op.tauschen(neu, ziel, melde=gemeldet.append)
                self.assertTrue(os.path.isfile(exe), "die laufende Kopie steht wieder an ihrem Platz")
                self.assertEqual(["0.8.1", "0.8.1.neu"], sorted(os.listdir(ordner)))
                self.assertEqual([], gemeldet)
            finally:
                prozess.kill()
                prozess.wait(10)
            # Gegenprobe: beendet, geht der Tausch durch
            op.tauschen(neu, ziel)
            self.assertEqual(b"MZ-neu", Path(exe).read_bytes())
            self.assertEqual(["0.8.1"], sorted(os.listdir(ordner)))

    def test_app_laeuft_fragt_unter_macos_pgrep(self) -> None:
        """Gesamtpruefung 15.12.2026: Unter macOS hiess es immer "nein" - ein laufendes Buendel wurde getauscht und geloescht."""
        befehle: list = []

        def _pgrep(rc):
            def _ausfuehren(befehl, **_kw):
                befehle.append(befehl)
                return mock.Mock(returncode=rc)
            return _ausfuehren

        self.assertTrue(op.app_laeuft("darwin", ausfuehren=_pgrep(0)))
        self.assertFalse(op.app_laeuft("darwin", ausfuehren=_pgrep(1)))
        self.assertEqual(["pgrep", "-f", "/Orbit Play.app/Contents/MacOS/"], befehle[0])

        def _fehlt(*_a, **_k):
            raise FileNotFoundError("pgrep")

        self.assertFalse(op.app_laeuft("darwin", ausfuehren=_fehlt))
        self.assertFalse(op.app_laeuft("linux", ausfuehren=_pgrep(0)), "Linux: die AppImage wird ersetzt, nicht getauscht")

    def test_dmg_laesst_ein_laufendes_buendel_stehen(self) -> None:
        """Gesamtpruefung 15.12.2026: vor_dem_tausch wie bei der ZIP - die alte Kopie bleibt, die neue wird gemeldet und geht."""
        def _ausfuehren(befehl, **_kw):
            if befehl[:2] == ["hdiutil", "attach"]:
                os.makedirs(os.path.join(befehl[befehl.index("-mountpoint") + 1], "Orbit Play.app", "neu"))
            elif befehl[0] == "ditto":
                shutil.copytree(befehl[1], befehl[2])
            elif befehl[:2] == ["hdiutil", "detach"]:
                shutil.rmtree(os.path.join(befehl[2], "Orbit Play.app"))

        def _laeuft() -> None:
            raise op.LaeuftNoch()

        with tempfile.TemporaryDirectory() as ordner:
            programme = os.path.join(ordner, "Applications")
            os.makedirs(os.path.join(programme, "Orbit Play.app", "alt"))
            neu: list = []
            with self.assertRaises(op.LaeuftNoch):
                op.dmg_einrichten(os.path.join(ordner, "x.dmg"), programme, ausfuehren=_ausfuehren, vor_dem_tausch=_laeuft,
                                  melde_neu=neu.append)
            self.assertEqual(["Orbit Play.app"], os.listdir(programme))
            self.assertEqual(["alt"], os.listdir(os.path.join(programme, "Orbit Play.app")))
            self.assertEqual([os.path.join(programme, "Orbit Play.app.neu")], neu)

    def test_halb_entpackte_ordner_werden_weggeraeumt(self) -> None:
        """Pruefung 15.12.2026: Wurde das Programm beim Entpacken geschlossen, blieb ``0.8.1.neu`` liegen - unter macOS je rund 600 MB
        als ``Orbit Play.app.neu2``, ``.neu3`` ... Nur die Namen, die das Programm selbst vergibt; ``.alt`` und Fremdes bleiben."""
        with tempfile.TemporaryDirectory() as a:
            for name in ("0.8.1.neu", "0.8.1.neu2", "Orbit Play.app.neu", "Orbit Play.app.neu3", "0.8.1.alt", "Fotos.neu", "0.8.1"):
                os.makedirs(os.path.join(a, name, "Orbit Play"))
            Path(a, "notiz.neu").write_bytes(b"x")
            gemeldet: list = []
            self.assertEqual(4, len(op.reste_aufraeumen(a, melde=gemeldet.append)))
            self.assertEqual(["0.8.1", "0.8.1.alt", "Fotos.neu", "notiz.neu"], sorted(os.listdir(a)))
            # Schlusspruefung 15.12.2026: jeder Ordner wird vor dem Loeschen gemeldet (test_stille_aktionen) - nur die eigenen
            self.assertEqual(["0.8.1.neu", "0.8.1.neu2", "Orbit Play.app.neu", "Orbit Play.app.neu3"],
                             sorted(os.path.basename(p) for p in gemeldet))

    def test_zwischenordner_sind_keine_app(self) -> None:
        """Pruefung 15.12.2026: Ein halb entpackter ``0.8.1.neu``-Ordner war neuer als die fertige Kopie und gewann die Suche."""
        with tempfile.TemporaryDirectory() as wurzel:
            umgebung = {"LOCALAPPDATA": os.path.join(wurzel, "Local")}
            portabel = os.path.join(wurzel, "Local", "Programs", "Orbit Play Portable")
            fertig, halb, alt = (os.path.join(portabel, ordner, "Orbit Play", "OrbitPlay.exe") for ordner in ("0.8.1", "0.8.1.neu", "0.8.1.alt"))
            for exe in (fertig, halb, alt):
                os.makedirs(os.path.dirname(exe))
                Path(exe).write_bytes(b"MZ")
            frueher = time.time() - 100
            os.utime(fertig, (frueher, frueher))
            self.assertEqual(fertig, op.app_finden(system="win32", umgebung=umgebung, heim=wurzel))
            self.assertEqual(fertig, op.app_finden(halb, system="win32", umgebung=umgebung, heim=wurzel), "auch nicht als gemerkter Pfad")

    def test_ein_benutzerordner_mit_neu_im_namen_ist_kein_zwischenordner(self) -> None:
        """Schlusspruefung 15.12.2026: Zwischenordner sind nur die Namen, die das Programm vergibt (``0.8.1.neu``,
        ``Orbit Play.app.alt2``). Hiess der Benutzer ``anna.neu`` oder ``Peter.Alt``, fand die Suche die App sonst nie."""
        for benutzer in ("anna.neu", "Peter.Alt", "x.alt2"):
            with self.subTest(benutzer=benutzer), tempfile.TemporaryDirectory() as wurzel:
                heim = os.path.join(wurzel, benutzer)
                umgebung = {"LOCALAPPDATA": os.path.join(heim, "AppData", "Local")}
                exe = os.path.join(heim, "AppData", "Local", "Programs", "Orbit Play Portable", "0.8.1", "Orbit Play",
                                   "OrbitPlay.exe")
                os.makedirs(os.path.dirname(exe))
                Path(exe).write_bytes(b"MZ")
                self.assertEqual(exe, op.app_finden(system="win32", umgebung=umgebung, heim=heim))
                self.assertEqual(exe, op.app_finden(exe, system="win32", umgebung=umgebung, heim=heim), "der gemerkte Pfad")
                self.assertFalse(op._im_zwischenordner(os.path.join(heim, "Downloads", "OrbitPlay-0.8.1.AppImage")))
        for eigen in ("0.8.1.neu", "0.8.1.ALT", "Orbit Play.app.neu2", "Orbit Play.app.alt"):
            with self.subTest(eigen=eigen):
                self.assertTrue(op._im_zwischenordner(os.path.join("C", "Programs", eigen, "Orbit Play", "OrbitPlay.exe")))

    def test_vor_dem_tausch_laesst_sich_der_tausch_noch_verhindern(self) -> None:
        """Pruefung 15.12.2026: In den 23-28 s Entpacken kann Orbit Play gestartet worden sein - dann bleibt die alte Kopie."""
        with tempfile.TemporaryDirectory() as ordner:
            zip_pfad = os.path.join(ordner, "a.zip")
            Path(zip_pfad).write_bytes(_zip({"Orbit Play/OrbitPlay.exe": b"MZ-neu"}))
            ziel = os.path.join(ordner, "0.8.1")
            os.makedirs(os.path.join(ziel, "Orbit Play"))
            Path(ziel, "Orbit Play", "OrbitPlay.exe").write_bytes(b"MZ-alt")

            def _laeuft() -> None:
                raise op.LaeuftNoch()

            with self.assertRaises(op.LaeuftNoch):
                op.zip_entpacken(zip_pfad, ziel, vor_dem_tausch=_laeuft)
            self.assertEqual(b"MZ-alt", Path(ziel, "Orbit Play", "OrbitPlay.exe").read_bytes())
            self.assertEqual(["0.8.1", "a.zip"], sorted(os.listdir(ordner)), "kein .neu")
            gefragt: list = []
            op.zip_entpacken(zip_pfad, ziel, vor_dem_tausch=lambda: gefragt.append(os.path.isfile(
                os.path.join(ziel + ".neu", "Orbit Play", "OrbitPlay.exe"))))
            self.assertEqual([True], gefragt, "erst ganz entpackt, dann gefragt")
            self.assertEqual(b"MZ-neu", Path(ziel, "Orbit Play", "OrbitPlay.exe").read_bytes())

    def test_scheitert_auch_das_zuruecktauschen_sagt_der_fehler_wo_die_alte_liegt(self) -> None:
        """Pruefung 15.12.2026: Bisher kam der Fehler des Zuruecktauschens heraus, und die Seite sagte "unveraendert"."""
        with tempfile.TemporaryDirectory() as ordner:
            neu, ziel = os.path.join(ordner, "neu"), os.path.join(ordner, "ziel")
            os.makedirs(neu)
            os.makedirs(ziel)
            Path(ziel, "alt.txt").write_bytes(b"1")
            echtes_replace = os.replace

            def _beide_scheitern(quelle, nach):
                if quelle == neu or os.path.basename(quelle).startswith("ziel.alt"):
                    raise PermissionError(5, "Zugriff verweigert")
                return echtes_replace(quelle, nach)

            with mock.patch.object(op.os, "replace", side_effect=_beide_scheitern), self.assertRaises(op.TauschFehler) as fehler:
                op.tauschen(neu, ziel)
            self.assertEqual(os.path.join(ordner, "ziel.alt"), fehler.exception.alt)
            self.assertTrue(Path(fehler.exception.alt, "alt.txt").is_file(), "die alte Kopie ist da - nur umbenannt")

    def test_app_laeuft_nur_unter_windows_gefragt(self) -> None:
        antwort = mock.Mock(stdout='"OrbitPlay.exe","4711","Console","1","90.000 K"\n')
        self.assertTrue(op.app_laeuft("win32", ausfuehren=lambda *a, **k: antwort))
        self.assertFalse(op.app_laeuft("win32", ausfuehren=lambda *a, **k: mock.Mock(stdout="INFO: Keine Tasks")))
        self.assertFalse(op.app_laeuft("linux", ausfuehren=lambda *a, **k: antwort))

    def test_tasklist_wird_als_bytes_gelesen(self) -> None:
        """Vor-Release-Pruefung 14.12.2026: Ohne Treffer schreibt tasklist auf deutschem Windows "ausgef\\x81hrt" (OEM-Codepage).
        Mit text=True brach der Lesefaden daran ab (UnicodeDecodeError, als unbehandelter Fehler festgehalten)."""
        gesehen: list = []

        def _tasklist(befehl, **kw):
            gesehen.append(kw)
            if kw.get("text") or kw.get("encoding") or kw.get("universal_newlines"):
                raise AssertionError("tasklist darf nicht als Text gelesen werden: %r" % kw)
            return mock.Mock(stdout=b"INFO: Es werden keine Aufgaben mit den angegebenen Kriterien ausgef\x81hrt.\r\n")

        self.assertFalse(op.app_laeuft("win32", ausfuehren=_tasklist))
        self.assertEqual(1, len(gesehen))
        self.assertTrue(op.app_laeuft("win32", ausfuehren=lambda *a, **k: mock.Mock(
            stdout=b'"OrbitPlay.exe","4711","Console","1","90.000 K"\r\n')))

    def test_die_selbst_eingerichtete_portable_fassung_wird_gefunden(self) -> None:
        with tempfile.TemporaryDirectory() as lokal:
            exe = os.path.join(lokal, "Programs", "Orbit Play Portable", "0.8.1", "Orbit Play", "OrbitPlay.exe")
            os.makedirs(os.path.dirname(exe))
            Path(exe).write_bytes(b"MZ")
            self.assertEqual(os.path.join(lokal, "Programs", "Orbit Play Portable"),
                             op.zielordner("win32", {"LOCALAPPDATA": lokal}))
            self.assertEqual(exe, op.app_finden("", "win32", {"LOCALAPPDATA": lokal}, heim=lokal))

    def test_der_ort_des_setups_wird_auch_ohne_startmenue_gefunden(self) -> None:
        """Gemessen 13.12.2026: Das Setup 0.8.1 legt nach Programs\\Orbit Play\\Orbit Play\\OrbitPlay.exe ab - zwei
        Ebenen tief. Ohne Startmenue-Eintrag (im Assistenten abwaehlbar) fand die Suche die App vorher nicht."""
        with tempfile.TemporaryDirectory() as wurzel:
            lokal = os.path.join(wurzel, "Local")
            appdata = os.path.join(wurzel, "Roaming")
            umgebung = {"LOCALAPPDATA": lokal, "APPDATA": appdata}
            exe = os.path.join(lokal, "Programs", "Orbit Play", "Orbit Play", "OrbitPlay.exe")
            os.makedirs(os.path.dirname(exe))
            Path(exe).write_bytes(b"MZ")
            self.assertEqual(exe, op.app_finden(system="win32", umgebung=umgebung, heim=wurzel))
            # Die Verknuepfung des Setups bleibt vorn.
            lnk = os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", "Orbit Play.lnk")
            os.makedirs(os.path.dirname(lnk))
            Path(lnk).write_bytes(b"L")
            self.assertEqual(lnk, op.app_finden(system="win32", umgebung=umgebung, heim=wurzel))


class KatalogTests(unittest.TestCase):

    def test_orbit_play_hat_eine_startbare_zeile(self) -> None:
        eintrag = kd.dienst(op.DIENST)
        self.assertIsNotNone(eintrag, "Der Nutzer wollte den Payload bei Konsole & Payloads sehen.")
        self.assertEqual(op.PORT, eintrag.port)
        self.assertEqual(op.MUSTER, eintrag.payload_muster)
        self.assertEqual("", eintrag.web, "die Seite des Helfers ist die Kachel auf der PS5, keine Seite fuer den PC")

    def test_der_helfer_liegt_bei(self) -> None:
        dateien = sorted((PROJEKT / "helloworld").glob(op.MUSTER))
        self.assertTrue(dateien)
        self.assertTrue(op.fassung_aus_datei(dateien[-1].name))

    def test_texte_der_zeile_in_allen_sprachen(self) -> None:
        eintrag = kd.dienst(op.DIENST)
        for schluessel in (eintrag.name_schluessel, eintrag.zweck_schluessel):
            for sprache in SUPPORTED_LANGUAGES:
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    self.assertTrue(STRINGS[schluessel][sprache])


class KnopfTests(unittest.TestCase):

    def test_knopf_13_zeigt_die_seite(self) -> None:
        self.assertEqual(("konsole.btn_orbitplay", "orbitplay"), KLASSE._KONSOLE_KNOEPFE[12])
        self.assertEqual("_konsole_orbit_zeigen", KLASSE._KONSOLE_SEITEN["orbitplay"])
        self.assertEqual(("_konsole_orbit", "_konsole_orbit_bauen", "konsole.btn_orbitplay"),
                         KLASSE._KONSOLE_SEITENBAU["orbitplay"])
        self.assertEqual("13. Orbit-Play-PS5", STRINGS["konsole.btn_orbitplay"]["de"])

    def test_alle_texte_der_seite_in_allen_sprachen_mit_denselben_platzhaltern(self) -> None:
        import re
        schluessel = [s for s in STRINGS if s.startswith("orbitplay.")]
        self.assertGreater(len(schluessel), 30)
        for s in schluessel:
            platzhalter = set(re.findall(r"\{(\w+)\}", STRINGS[s]["de"]))
            for sprache in SUPPORTED_LANGUAGES:
                with self.subTest(schluessel=s, sprache=sprache):
                    self.assertTrue(STRINGS[s][sprache])
                    self.assertEqual(platzhalter, set(re.findall(r"\{(\w+)\}", STRINGS[s][sprache])))

    def test_der_hinweis_nach_dem_senden_nennt_die_app_auf_der_ps5(self) -> None:
        """Nutzer 12.12.2026: Nach dem Senden muss man auf der PS5 die App oeffnen, um den Code zu sehen."""
        self.assertIn("„Orbit Play“", STRINGS["orbitplay.gesendet_text"]["de"])
        self.assertIn("Vertrauenscode", STRINGS["orbitplay.gesendet_text"]["de"])
        self.assertIn('"Orbit Play"', STRINGS["orbitplay.gesendet_text"]["en"])


def _warten(bedingung, grenze: float = 20.0) -> bool:
    ende = time.monotonic() + grenze

    def _takt() -> None:
        if bedingung() or time.monotonic() > ende:
            _WURZEL.quit()
        else:
            _WURZEL.after(20, _takt)

    _WURZEL.after(0, _takt)
    _WURZEL.mainloop()
    try:
        _WURZEL.update()
    except Exception:  # noqa: BLE001
        pass
    return bool(bedingung())


def _suchen(widget, art):
    treffer = []
    for kind in widget.winfo_children():
        if isinstance(kind, art):
            treffer.append(kind)
        treffer.extend(_suchen(kind, art))
    return treffer


@unittest.skipUnless(_TK_DA, "ohne Anzeige keine Seite")
class SeiteTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = KLASSE(_WURZEL)
        cls.app._current_language = "de"
        cls.app._ansicht_beschriften()

    def setUp(self) -> None:
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("orbitplay")
        _WURZEL.update()
        self.seite = self.app._konsole_orbit
        self.app._konsole_ip_var().set("192.0.2.7")
        self.addCleanup(lambda: self.app._konsole_seite_setzen("uebersicht"))
        # Kein echtes tasklist: Laeuft beim Testen ein Orbit Play auf dem Rechner, kaemen sonst andere Meldungen.
        laeuft = mock.patch.object(op, "app_laeuft", return_value=False)
        laeuft.start()
        self.addCleanup(laeuft.stop)

    def _knopf(self, schluessel: str):
        text = self.app._t(schluessel)
        return [k for k in _suchen(self.seite, APP.RoundedButton) if str(k.cget("text")) == text][0]

    def _texte(self) -> list:
        return [str(k.cget("text")) for k in _suchen(self.seite, tk.Label)]

    def test_die_seite_fuellt_die_rechte_flaeche_wie_eine_weboberflaeche(self) -> None:
        """'bei Bedarf so gross wie beim Prospero Manager' - dieselbe Zelle, dehnbar in beide Richtungen."""
        info = self.seite.grid_info()
        self.assertEqual((1, 1), (int(info["row"]), int(info["column"])))
        self.assertEqual(set("nesw"), set(str(info["sticky"])))

    def test_zeigt_die_mitgelieferte_fassung(self) -> None:
        datei = self.app._konsole_payload_datei(op.MUSTER)
        self.assertTrue(any(op.fassung_aus_datei(datei) in t for t in self._texte() if t.startswith("Mitgeliefert")))

    def test_senden_zeigt_den_hinweis_auf_die_app_der_ps5_und_den_code(self) -> None:
        ftp = _FtpAttrappe({op.VERTRAUENSCODE_PFAD: b"604218\n"})
        aus = kd.Uebersicht(adresse="192.0.2.7", staende=[kd.Stand(kd.dienst(op.DIENST), laeuft=False)])

        def _gesendet(*_a, ergebnis=None, **_k) -> bool:
            if ergebnis is not None:
                ergebnis["gesendet"] = True             # wie das Original: Die Datei ist angekommen
            return True

        with mock.patch.object(kd, "pruefen", return_value=aus), \
                mock.patch.object(self.app, "_konsole_elfldr_sicherstellen", side_effect=lambda ip, u, t, melden=None: u), \
                mock.patch.object(self.app, "_konsole_dienst_starten", side_effect=_gesendet) as starten, \
                mock.patch.object(self.app, "_konsole_ftp_bereit", return_value=True), \
                mock.patch.object(self.app, "_ampr_ftp_connect", return_value=ftp) as verbinden, \
                mock.patch.object(APP.messagebox, "showinfo") as hinweis:
            self._knopf("orbitplay.btn_senden")._command()
            self.assertTrue(_warten(lambda: hinweis.called))
        starten.assert_called_once()
        # Vor-Release-Pruefung 14.12.2026: der eben gepruefte Port aus den Einstellungen, nicht die Portliste
        verbinden.assert_called_once_with("192.0.2.7", self.app._ps5_ftp_port())
        self.assertEqual(op.DIENST, starten.call_args[0][0])
        titel, text = hinweis.call_args[0][:2]
        self.assertIn("Orbit Play", titel)
        self.assertIn("Medien-Reihe die App „Orbit Play“", text)
        self.assertIn("604218", text)
        self.assertIn("604218", self._texte())
        self.assertEqual("", getattr(self.app, "_konsole_webdienst_aktiv", ""), "die Sperre der Knoepfe 4-8 ist wieder frei")

    def test_lief_der_helfer_schon_wird_nichts_gesendet_und_kein_fenster_gezeigt(self) -> None:
        laeuft = kd.Uebersicht(adresse="192.0.2.7", staende=[kd.Stand(kd.dienst(op.DIENST), laeuft=True)])
        with mock.patch.object(kd, "pruefen", return_value=laeuft), \
                mock.patch.object(self.app, "_konsole_dienst_starten") as starten, \
                mock.patch.object(self.app, "_konsole_ftp_bereit", return_value=False), \
                mock.patch.object(APP.messagebox, "showinfo") as hinweis:
            self._knopf("orbitplay.btn_senden")._command()
            erwartet = self.app._t("orbitplay.status_lief_schon")
            self.assertTrue(_warten(lambda: erwartet in self._texte()))
        starten.assert_not_called()
        hinweis.assert_not_called()

    def test_ohne_adresse_geht_nichts_los(self) -> None:
        self.app._konsole_ip_var().set("")
        with mock.patch.object(kd, "pruefen") as pruefen:
            self._knopf("orbitplay.btn_senden")._command()
            _WURZEL.update()
        pruefen.assert_not_called()
        self.assertIn(self.app._t("orbitplay.err_no_host"), self._texte())

    def test_app_starten_nimmt_den_gemerkten_pfad(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            exe = os.path.join(ordner, "OrbitPlay.exe")
            Path(exe).write_bytes(b"MZ")
            with mock.patch.object(self.app, "_load_setting",
                                   side_effect=lambda k, d=None: exe if k == op.EINSTELLUNG_APP else d), \
                    mock.patch.object(op, "startbefehl", return_value=("datei", [exe])) as befehl, \
                    mock.patch.object(APP.os, "startfile", create=True) as startfile:
                self._knopf("orbitplay.btn_starten")._command()
            befehl.assert_called_once_with(exe)
            startfile.assert_called_once_with(exe)
        self.assertTrue(any(t.startswith("Orbit Play ist gestartet") and "192.0.2.7" in t for t in self._texte()))

    def test_ohne_adresse_nennt_der_start_keine_fragezeichen_adresse(self) -> None:
        """Gemessen 13.12.2026: ohne bekannte Adresse stand "die Adresse ? und den Vertrauenscode" in der Meldung."""
        self.app._konsole_ip_var().set("")
        with tempfile.TemporaryDirectory() as ordner:
            exe = os.path.join(ordner, "OrbitPlay.exe")
            Path(exe).write_bytes(b"MZ")
            with mock.patch.object(self.app, "_load_setting",
                                   side_effect=lambda k, d=None: exe if k == op.EINSTELLUNG_APP else d), \
                    mock.patch.object(op, "startbefehl", return_value=("datei", [exe])), \
                    mock.patch.object(APP.os, "startfile", create=True):
                self._knopf("orbitplay.btn_starten")._command()
        _WURZEL.update()
        self.assertIn(STRINGS["orbitplay.status_gestartet_ohne_ip"]["de"], self._texte())
        self.assertFalse([t for t in self._texte() if "Adresse ?" in t], self._texte())
        try:
            self.app._current_language = "en"
            self.app._konsole_orbit_beschriften()
            _WURZEL.update()
            self.assertIn(STRINGS["orbitplay.status_gestartet_ohne_ip"]["en"], self._texte())
        finally:
            self.app._current_language = "de"
            self.app._konsole_orbit_beschriften()

    def test_jede_startmeldung_hat_eine_fassung_ohne_adresse(self) -> None:
        for schluessel in ("orbitplay.status_gestartet", "orbitplay.status_eingerichtet"):
            for sprache in SUPPORTED_LANGUAGES:
                mit, ohne = STRINGS[schluessel][sprache], STRINGS[schluessel + "_ohne_ip"][sprache]
                self.assertIn("{ip}", mit)
                self.assertNotIn("{ip}", ohne)
                self.assertEqual("{pfad}" in mit, "{pfad}" in ohne, (schluessel, sprache))

    def test_meldungen_folgen_dem_sprachwechsel(self) -> None:
        self.app._konsole_ip_var().set("")
        self._knopf("orbitplay.btn_senden")._command()
        _WURZEL.update()
        self.assertIn(STRINGS["orbitplay.err_no_host"]["de"], self._texte())
        try:
            self.app._current_language = "en"
            self.app._konsole_orbit_beschriften()
            _WURZEL.update()
            self.assertIn(STRINGS["orbitplay.err_no_host"]["en"], self._texte())
        finally:
            self.app._current_language = "de"
            self.app._konsole_orbit_beschriften()

    def test_nur_noch_die_noetigen_knoepfe(self) -> None:
        """Nutzer 12.12.2026: "Es braucht gar nicht alle knoepfe" - Pruefen, Code lesen, Programm waehlen und die
        Freigabeseite sind weg; dafuer die Liste der Dateien fuer dieses System."""
        texte = {str(k.cget("text")) for k in _suchen(self.seite, APP.RoundedButton)}
        erwartet = {self.app._t(s) for s in ("orbitplay.btn_senden", "orbitplay.btn_starten", "orbitplay.btn_anleitung",
                                             "orbitplay.btn_abbrechen", "konsole.btn_uebersicht")}
        erwartet |= {self.app._t("orbitplay.angebot_" + a.schluessel) for a in op.angebote()}
        self.assertEqual(erwartet, texte - {self.app._t("orbitplay.btn_kopieren")} - {""})

    def test_ohne_passende_datei_sagt_die_seite_warum(self) -> None:
        """Intel-Mac: statt einer leeren Liste der Hinweis, dass es Orbit Play auf dem Mac nur fuer Apple Silicon gibt."""
        def _neu_bauen() -> None:
            self.app._konsole_seite_setzen("uebersicht")
            self.app._konsole_orbit.destroy()
            self.app._konsole_orbit = None
            self.app._konsole_seite_setzen("orbitplay")
            _WURZEL.update()
            self.seite = self.app._konsole_orbit

        try:
            with mock.patch.object(op, "angebote", return_value=[]):
                _neu_bauen()
            texte = self._texte()
            self.assertIn(self.app._t("orbitplay.hint_nur_apple_silicon"), texte)
            knoepfe = {str(k.cget("text")) for k in _suchen(self.seite, APP.RoundedButton)}
            self.assertFalse(any(self.app._t("orbitplay.angebot_" + a.schluessel) in knoepfe for a in op.ANGEBOTE))
        finally:
            _neu_bauen()                                    # die echte Seite fuer die anderen Tests
        self.assertNotIn(self.app._t("orbitplay.hint_nur_apple_silicon"), self._texte())

    def test_die_dmg_fragt_nur_wenn_dort_schon_eine_app_liegt(self) -> None:
        """Schlusspruefung 15.12.2026: Die DMG fragte bei jedem Einrichten, ob Orbit Play laeuft - pgrep trifft auch eine App, die aus
        der eingehaengten DMG oder /Applications laeuft. Ohne Kopie im Zielordner hiess es dann "die bisherige Kopie ist unveraendert"."""
        mac = [a for a in op.ANGEBOTE if a.art == "dmg"]
        self.assertEqual(1, len(mac))

        def _neu_bauen() -> None:
            self.app._konsole_seite_setzen("uebersicht")
            self.app._konsole_orbit.destroy()
            self.app._konsole_orbit = None
            self.app._konsole_seite_setzen("orbitplay")
            _WURZEL.update()
            self.seite = self.app._konsole_orbit

        fassung = op.fassung_aus_datei(self.app._konsole_payload_datei(op.MUSTER))
        name = mac[0].datei(fassung)
        inhalt = b"DMG"
        beenden = self.app._t("orbitplay.status_erst_beenden")
        ohne_pfad = self.app._t("orbitplay.status_laden_fehler", fehler="?")
        try:
            with mock.patch.object(op, "angebote", return_value=mac):
                _neu_bauen()
            for kopie_da in (False, True):
                with self.subTest(kopie_da=kopie_da):
                    _abrufe, urlopen = self._laden_mit({name: inhalt}, _release_json(fassung, {name: inhalt}), mac[0].schluessel)
                    with tempfile.TemporaryDirectory() as ziel, tempfile.TemporaryDirectory() as ablage, \
                            mock.patch.object(op, "zielordner", return_value=ziel), \
                            mock.patch.object(op, "download_ordner", return_value=ablage), \
                            mock.patch.object(op, "app_laeuft", return_value=True), \
                            mock.patch.object(APP.urllib.request, "urlopen", side_effect=urlopen), \
                            mock.patch.object(op, "dmg_einrichten", return_value="") as einrichter, \
                            mock.patch.object(self.app, "_save_setting") as speichern:
                        if kopie_da:
                            Path(ziel, op.MAC_BUENDEL, "Contents", "MacOS").mkdir(parents=True)
                        self._knopf("orbitplay.angebot_" + mac[0].schluessel)._command()
                        self.assertTrue(_warten(lambda: beenden in self._texte() or ohne_pfad in self._texte()), self._texte())
                        speichern.assert_not_called()
                        if kopie_da:
                            einrichter.assert_not_called()
                            self.assertIn(beenden, self._texte())
                        else:
                            einrichter.assert_called_once()
                            self.assertIsNone(einrichter.call_args.kwargs["vor_dem_tausch"], "nichts zu ersetzen, nichts zu fragen")
                            self.assertNotIn(beenden, self._texte())
        finally:
            _neu_bauen()                                    # die echte Seite fuer die anderen Tests

    def test_anleitung_in_der_sprache_der_oberflaeche(self) -> None:
        knopf = self._knopf("orbitplay.btn_anleitung")
        for sprache, datei in (("de", "Orbit_Play.html"), ("en", "Orbit_Play_EN.html"), ("fr", "Orbit_Play_FR.html")):
            with self.subTest(sprache=sprache), mock.patch.object(self.app, "_oeffnen_oder_melden") as oeffnen:
                self.app._current_language = sprache
                try:
                    knopf._command()
                finally:
                    self.app._current_language = "de"
                oeffnen.assert_called_once()
                self.assertEqual(datei, os.path.basename(oeffnen.call_args[0][0]))

    def _laden_mit(self, dateien: dict, release_json: bytes, angebot: str):
        """Klickt einen Eintrag der Liste; das Netz ist eine Attrappe, die nur die Freigabe des Autors kennt."""
        abrufe: list = []

        class _Antwort(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *_a):
                self.close()

        def _urlopen(anfrage, timeout=None):
            adresse = anfrage.full_url
            abrufe.append(adresse)
            name = adresse.rsplit("/", 1)[1]
            return _Antwort(release_json if name == op.RELEASE_JSON else dateien[name])

        return abrufe, _urlopen

    @unittest.skipUnless(os.name == "nt", "die Windows-Eintraege gibt es nur unter Windows")
    def test_das_setup_liegt_in_einem_eigenen_ordner_der_danach_weg_ist(self) -> None:
        """Gesamtpruefung 28.12.2026: Es lag unter festem Namen in %TEMP% und startete von dort mit Administratorrechten."""
        fassung = op.fassung_aus_datei(self.app._konsole_payload_datei(op.MUSTER))
        angebot = next(a for a in op.angebote() if a.art == "setup")
        name = angebot.datei(fassung)
        _abrufe, urlopen = self._laden_mit({name: b"MZ"}, _release_json(fassung, {name: b"MZ"}), angebot.schluessel)
        gestartet: list = []

        def _run(befehl, **_k):
            gestartet.append((befehl[0], Path(befehl[0]).read_bytes()))
            return mock.Mock(returncode=5)                  # abgebrochen: danach wird nichts gesucht oder gestartet

        with tempfile.TemporaryDirectory() as ziel, tempfile.TemporaryDirectory() as ablage, \
                mock.patch.object(op, "zielordner", return_value=ziel), \
                mock.patch.object(op, "download_ordner", return_value=ablage), \
                mock.patch.object(APP.urllib.request, "urlopen", side_effect=urlopen), \
                mock.patch.object(self.app, "_save_setting"), \
                mock.patch.object(APP.subprocess, "run", side_effect=_run):
            self._knopf("orbitplay.angebot_" + angebot.schluessel)._command()
            self.assertTrue(_warten(lambda: bool(gestartet) and not os.path.exists(os.path.dirname(gestartet[0][0]))),
                            "Der Ordner des Setups blieb liegen.")
        pfad, inhalt = gestartet[0]
        self.assertEqual((name, b"MZ"), (os.path.basename(pfad), inhalt))
        self.assertTrue(os.path.basename(os.path.dirname(pfad)).startswith("ps5conv_setup_"), pfad)

    @unittest.skipUnless(os.name == "nt", "die Windows-Eintraege gibt es nur unter Windows")
    def test_portabel_laden_prueft_entpackt_merkt_und_startet(self) -> None:
        fassung = op.fassung_aus_datei(self.app._konsole_payload_datei(op.MUSTER))
        name = "OrbitPlay-%s-windows-x64.zip" % fassung
        inhalt = _zip({"Orbit Play/OrbitPlay.exe": b"MZ"})
        abrufe, urlopen = self._laden_mit({name: inhalt}, _release_json(fassung, {name: inhalt}), "windows_portable")
        gespeichert: dict = {}
        with tempfile.TemporaryDirectory() as ziel, tempfile.TemporaryDirectory() as ablage, \
                mock.patch.object(op, "zielordner", return_value=ziel), \
                mock.patch.object(op, "download_ordner", return_value=ablage), \
                mock.patch.object(APP.urllib.request, "urlopen", side_effect=urlopen), \
                mock.patch.object(self.app, "_save_setting", side_effect=gespeichert.__setitem__), \
                mock.patch.object(APP.os, "startfile", create=True) as startfile:
            self._knopf("orbitplay.angebot_windows_portable")._command()
            self.assertTrue(_warten(lambda: startfile.called))
            exe = os.path.join(ziel, fassung, "Orbit Play", "OrbitPlay.exe")
            startfile.assert_called_once_with(exe)
            self.assertEqual(exe, gespeichert.get(op.EINSTELLUNG_APP))
            self.assertEqual([], os.listdir(ablage), "die ZIP wird nach dem Einrichten weggeraeumt")
        self.assertTrue(all(a.startswith(op.ANHANG_ANFANG + "v%s/" % fassung) for a in abrufe), abrufe)
        self.assertTrue(any(t.startswith("Orbit Play ist eingerichtet und gestartet") for t in self._texte()))

    def test_scheitert_das_senden_nennt_die_seite_den_grund(self) -> None:
        """Vor-Release-Pruefung 14.12.2026: Kam der Helfer gar nicht an, hiess es "antwortet nicht auf Port 34179"."""
        aus = kd.Uebersicht(adresse="192.0.2.7", staende=[kd.Stand(kd.dienst(op.DIENST), laeuft=False)])

        def _starten(_schluessel, _ip, melden=None, **_kw):
            melden("dienste.log_fehlgeschlagen", name="Orbit Play", grund="Verbindung abgelehnt")
            return False

        with mock.patch.object(kd, "pruefen", return_value=aus), \
                mock.patch.object(self.app, "_konsole_elfldr_sicherstellen", side_effect=lambda ip, u, t, melden=None: u), \
                mock.patch.object(self.app, "_konsole_dienst_starten", side_effect=_starten), \
                mock.patch.object(APP.messagebox, "showinfo") as hinweis:
            self._knopf("orbitplay.btn_senden")._command()
            erwartet = self.app._t("orbitplay.status_senden_fehler", grund="Verbindung abgelehnt")
            self.assertTrue(_warten(lambda: erwartet in self._texte()), self._texte())
        hinweis.assert_not_called()
        self.assertNotIn(self.app._t("orbitplay.status_nicht_gestartet", port=op.PORT), self._texte())

    def test_erneut_gezeigt_sucht_die_seite_die_app_neu(self) -> None:
        """Vor-Release-Pruefung 14.12.2026: Gefunden wurde nur beim Bau der Seite; eine inzwischen eingerichtete App - oder eine in
        anderer Fassung als der Helfer - sah man erst nach einem Neustart des Programms."""
        helfer = op.fassung_aus_datei(self.app._konsole_payload_datei(op.MUSTER))
        andere = os.path.join("C:" + os.sep, "Programs", "Orbit Play Portable", "0.0.1", "Orbit Play", "OrbitPlay.exe")
        passend = os.path.join("C:" + os.sep, "Programs", "Orbit Play Portable", helfer, "Orbit Play", "OrbitPlay.exe")
        for pfad, erwartet in ((andere, self.app._t("orbitplay.lbl_app_andere_fassung", pfad=andere, app="0.0.1", helfer=helfer)),
                               (passend, self.app._t("orbitplay.lbl_app_gefunden", pfad=passend))):
            with self.subTest(pfad=pfad), mock.patch.object(op, "app_finden", return_value=pfad):
                self.app._konsole_seite_setzen("uebersicht")
                self.app._konsole_orbit_zeigen()
                _WURZEL.update()
                self.assertIn(erwartet, self._texte())

    def _abbrechen_sichtbar(self) -> bool:
        return bool(self._knopf("orbitplay.btn_abbrechen").winfo_manager())

    @unittest.skipUnless(os.name == "nt", "die Windows-Eintraege gibt es nur unter Windows")
    def test_abgebrochenes_setup_meldet_sich_und_startet_nichts(self) -> None:
        """Vor-Release-Pruefung 14.12.2026: Die Rueckgabe des Setups zaehlte nicht - nach "Abbrechen" fand die Suche eine alte Kopie
        und meldete "eingerichtet und gestartet". Gegenprobe im selben Lauf: Waehrend des Setups ist "Abbrechen" schon weg."""
        fassung = op.fassung_aus_datei(self.app._konsole_payload_datei(op.MUSTER))
        name = "OrbitPlay-%s-windows-x64-setup.exe" % fassung
        inhalt = b"MZ-setup"
        _abrufe, urlopen = self._laden_mit({name: inhalt}, _release_json(fassung, {name: inhalt}), "windows_setup")
        setup_laeuft, setup_fertig, weiter = threading.Event(), threading.Event(), threading.Event()
        echt = APP.subprocess.run
        aufrufe: list = []

        def _setup(befehl, **kw):
            # Nur der Aufruf des Setups wartet; jeder andere (anderer Faden, andere Seite) geht durch - bis zum 15.12.2026 hielt die
            # Attrappe jeden ``subprocess.run`` im Prozess bis zu 60 s an und gab ihm Rueckgabe 2 (Pruefung).
            if not (isinstance(befehl, (list, tuple)) and befehl and os.path.basename(str(befehl[0])) == name):
                return echt(befehl, **kw)
            aufrufe.append(list(befehl))
            # Nur Ereignisse im Arbeitsfaden - Tk fragt allein der Hauptfaden. Laenger warten als _warten (20 s): Sonst endete der
            # Lauf von selbst, und der Knopf ginge mit dem Ende weg (Gegenprobe 14.12.2026: so mass der Test nichts).
            setup_laeuft.set()
            weiter.wait(60)
            setup_fertig.set()
            return mock.Mock(returncode=2)

        with tempfile.TemporaryDirectory() as ziel, tempfile.TemporaryDirectory() as ablage, \
                mock.patch.object(op, "zielordner", return_value=ziel), \
                mock.patch.object(op, "download_ordner", return_value=ablage), \
                mock.patch.object(APP.urllib.request, "urlopen", side_effect=urlopen), \
                mock.patch.object(APP.subprocess, "run", side_effect=_setup), \
                mock.patch.object(op, "app_finden", side_effect=lambda *_a, **_k: alte_kopie), \
                mock.patch.object(self.app, "_save_setting") as speichern, \
                mock.patch.object(APP.os, "startfile", create=True) as startfile:
            # Eine alte Kopie, die die Suche danach faende: Bis zum 14.12.2026 wurde sie gemerkt und gestartet.
            alte_kopie = os.path.join(ziel, "alt", "OrbitPlay.exe")
            os.makedirs(os.path.dirname(alte_kopie))
            Path(alte_kopie).write_bytes(b"MZ")
            self._knopf("orbitplay.angebot_windows_setup")._command()
            try:
                self.assertTrue(_warten(lambda: setup_laeuft.is_set() and not setup_fertig.is_set()
                                        and not self._abbrechen_sichtbar()),
                                "waehrend des Setups greift Abbrechen nicht mehr - der Knopf muss weg sein")
                # Pruefung 15.12.2026: Starten bleibt gesperrt, solange geladen und eingerichtet wird (die alte Kopie waere sonst
                # mitten im Tausch startbar).
                self.assertEqual("disabled", str(self._knopf("orbitplay.btn_starten")._state))
            finally:
                weiter.set()
            erwartet = self.app._t("orbitplay.status_setup_abgebrochen", code=2)
            self.assertTrue(_warten(lambda: erwartet in self._texte()), self._texte())
            self.assertEqual([name], [os.path.basename(befehl[0]) for befehl in aufrufe], "genau einmal das Setup")
            self.assertFalse(os.path.exists(os.path.dirname(aufrufe[0][0])), "der eigene Ordner des Setups ist danach weg")
            startfile.assert_not_called()
            speichern.assert_not_called()
            self.assertEqual([], os.listdir(ablage))

    def _zip_lauf(self, *, alte_kopie: bool, laeuft: "bool | list", entpacken: dict, ziel_sehen=None, vorher=None):
        """Laedt die portable ZIP; ``alte_kopie`` legt den Fassungsordner vorher an. Gibt (Texte, entpacken-Attrappe) zurueck.

        ``laeuft``: die Antwort von ``app_laeuft`` - eine Liste fuer mehrere Fragen nacheinander. ``ziel_sehen(ordner)`` sieht den
        Fassungsordner am Ende, solange es ihn noch gibt. ``vorher(zielordner, fassung)`` legt vor dem Klick etwas an; die
        Netzabrufe stehen danach in ``self.abrufe``.
        """
        fassung = op.fassung_aus_datei(self.app._konsole_payload_datei(op.MUSTER))
        name = "OrbitPlay-%s-windows-x64.zip" % fassung
        inhalt = _zip({"Orbit Play/OrbitPlay.exe": b"MZ"})
        self.abrufe, urlopen = self._laden_mit({name: inhalt}, _release_json(fassung, {name: inhalt}), "windows_portable")
        with tempfile.TemporaryDirectory() as ziel, tempfile.TemporaryDirectory() as ablage, \
                mock.patch.object(op, "zielordner", return_value=ziel), \
                mock.patch.object(op, "download_ordner", return_value=ablage), \
                mock.patch.object(op, "app_laeuft", **({"side_effect": laeuft} if isinstance(laeuft, list)
                                                       else {"return_value": laeuft})), \
                mock.patch.object(APP.urllib.request, "urlopen", side_effect=urlopen), \
                mock.patch.object(op, "zip_entpacken", **entpacken) as entpacker, \
                mock.patch.object(self.app, "_save_setting") as speichern, \
                mock.patch.object(APP.os, "startfile", create=True) as startfile:
            if alte_kopie:
                os.makedirs(os.path.join(ziel, fassung, "Orbit Play"))
                Path(ziel, fassung, "Orbit Play", "OrbitPlay.exe").write_bytes(b"MZ-alt")
            if vorher is not None:
                vorher(ziel, fassung)
            self._knopf("orbitplay.angebot_windows_portable")._command()
            # Der ganze feste Teil des Fehlertexts - "Herunterlade..." allein traf schon die Fortschrittszeile beim Laden.
            fertig = (self.app._t("orbitplay.status_erst_beenden"), self.app._t("orbitplay.status_ordner_gesperrt"),
                      self.app._t("orbitplay.status_alt_verschoben", pfad="").split("–")[0].strip(),
                      self.app._t("orbitplay.status_laden_fehler", fehler="").strip())
            self.assertTrue(_warten(lambda: any(f in t for t in self._texte() for f in fertig)), self._texte())
            startfile.assert_not_called()
            speichern.assert_not_called()
            if ziel_sehen is not None:
                ziel_sehen(os.path.join(ziel, fassung))
            return self._texte(), entpacker

    @unittest.skipUnless(os.name == "nt", "die Windows-Eintraege gibt es nur unter Windows")
    def test_laeuft_die_alte_kopie_noch_sagt_die_seite_das(self) -> None:
        """Haelt die alte Kopie Dateien offen, scheitert der Tausch (PermissionError) - ohne dass an ihr etwas fehlt. "Erst beenden"
        nur, wenn Orbit Play laeuft (vorher: nein, beim Fehler: ja); sonst ist der Ordner gesperrt (Explorer, Virenscanner;
        Pruefung 15.12.2026 - bis dahin hiess jeder PermissionError "laeuft noch")."""
        for laeuft, erwartet, nicht in (([False, True], "orbitplay.status_erst_beenden", "orbitplay.status_ordner_gesperrt"),
                                        ([False, False], "orbitplay.status_ordner_gesperrt", "orbitplay.status_erst_beenden")):
            with self.subTest(laeuft=laeuft):
                texte, _entpacker = self._zip_lauf(alte_kopie=True, laeuft=laeuft,
                                                   entpacken={"side_effect": PermissionError(32, "Datei wird verwendet")})
                self.assertIn(self.app._t(erwartet), texte)
                self.assertNotIn(self.app._t(nicht), texte)

    @unittest.skipUnless(os.name == "nt", "die Windows-Eintraege gibt es nur unter Windows")
    def test_startet_orbit_waehrend_des_entpackens_bleibt_die_alte_kopie(self) -> None:
        """Pruefung 15.12.2026: Vor dem Entpacken lief Orbit Play nicht, direkt vor dem Tausch schon - echte Entpackung, kein Tausch."""
        alt: list = []
        texte, entpacker = self._zip_lauf(alte_kopie=True, laeuft=[False, True], entpacken={"wraps": op.zip_entpacken},
                                          ziel_sehen=lambda ordner: alt.append((Path(ordner, "Orbit Play", "OrbitPlay.exe").read_bytes(),
                                                                                sorted(os.listdir(os.path.dirname(ordner))))))
        entpacker.assert_called_once()
        self.assertIn(self.app._t("orbitplay.status_erst_beenden"), texte)
        self.assertEqual(1, len(alt), "der Fassungsordner ist noch da")
        inhalt, nachbarn = alt[0]
        self.assertEqual(b"MZ-alt", inhalt, "die alte Kopie ist unveraendert")
        self.assertEqual(1, len(nachbarn), "kein .neu daneben: %s" % nachbarn)

    @unittest.skipUnless(os.name == "nt", "die Windows-Eintraege gibt es nur unter Windows")
    def test_scheitert_das_zuruecktauschen_nennt_die_seite_den_ort(self) -> None:
        texte, _entpacker = self._zip_lauf(alte_kopie=True, laeuft=False,
                                           entpacken={"side_effect": op.TauschFehler(r"C:\Ablage\0.8.1.alt")})
        self.assertIn(self.app._t("orbitplay.status_alt_verschoben", pfad=r"C:\Ablage\0.8.1.alt"), texte)

    @unittest.skipUnless(os.name == "nt", "die Windows-Eintraege gibt es nur unter Windows")
    def test_laeuft_orbit_schon_wird_nicht_erst_entpackt(self) -> None:
        """Abschlusspruefung 14.12.2026: Eine laufende EXE allein sperrt das Umbenennen nicht (zweimal gemessen) - der Tausch
        haette die laufende Kopie teilweise geloescht. Die Seite fragt vorher und entpackt gar nicht erst."""
        texte, entpacker = self._zip_lauf(alte_kopie=True, laeuft=True, entpacken={"return_value": "x"})
        entpacker.assert_not_called()
        self.assertIn(self.app._t("orbitplay.status_erst_beenden"), texte)
        # Gesamtpruefung 15.12.2026: gefragt wird vor dem Laden - bis dahin erst nach den 249 MB, die danach wieder weggingen
        self.assertEqual([op.RELEASE_JSON], [a.rsplit("/", 1)[1] for a in self.abrufe])

    @unittest.skipUnless(os.name == "nt", "die Windows-Eintraege gibt es nur unter Windows")
    def test_ein_halb_entpackter_rest_wird_gemeldet_und_weggeraeumt(self) -> None:
        """Gesamtpruefung 15.12.2026: Die Meldung ging mit Schluesselwoertern an _spaeter (TypeError) - der Rest blieb liegen, und
        jedes weitere Laden scheiterte daran mit "Herunterladen oder Einrichten fehlgeschlagen"."""
        echt = self.app._t
        with mock.patch.object(self.app, "_t", side_effect=echt) as texte_gefragt:
            texte, _entpacker = self._zip_lauf(
                alte_kopie=True, laeuft=True, entpacken={"return_value": "x"},
                vorher=lambda ziel, fassung: os.makedirs(os.path.join(ziel, fassung + ".neu", "Orbit Play")),
                ziel_sehen=lambda ordner: self.assertEqual([os.path.basename(ordner)],
                                                           os.listdir(os.path.dirname(ordner))))
        self.assertIn(self.app._t("orbitplay.status_erst_beenden"), texte)
        gemeldet = [k.kwargs.get("ordner") for k in texte_gefragt.call_args_list if k.args[:1] == ("orbitplay.status_reste_weg",)]
        self.assertTrue(gemeldet and gemeldet[0].endswith(".neu"), gemeldet)

    @unittest.skipUnless(os.name == "nt", "die Windows-Eintraege gibt es nur unter Windows")
    def test_abbrechen_nach_dem_laden_richtet_nichts_ein(self) -> None:
        """Gesamtpruefung 15.12.2026: Ein Klick auf "Abbrechen" nach der letzten Abfrage in laden ging verloren - eingerichtet und
        gestartet wurde trotzdem."""
        fassung = op.fassung_aus_datei(self.app._konsole_payload_datei(op.MUSTER))
        name = "OrbitPlay-%s-windows-x64.zip" % fassung
        inhalt = _zip({"Orbit Play/OrbitPlay.exe": b"MZ"})
        _abrufe, urlopen = self._laden_mit({name: inhalt}, _release_json(fassung, {name: inhalt}), "windows_portable")
        abbrechen = self._knopf("orbitplay.btn_abbrechen")

        def _laden(anhang, ziel, oeffnen, fortschritt=None, abbruch=None):
            Path(ziel).write_bytes(inhalt)
            abbrechen._command()                  # nach der letzten Abfrage von abbruch()

        with tempfile.TemporaryDirectory() as ziel, tempfile.TemporaryDirectory() as ablage, \
                mock.patch.object(op, "zielordner", return_value=ziel), \
                mock.patch.object(op, "download_ordner", return_value=ablage), \
                mock.patch.object(APP.urllib.request, "urlopen", side_effect=urlopen), \
                mock.patch.object(APP.programm_update, "laden", side_effect=_laden), \
                mock.patch.object(op, "zip_entpacken") as entpacker, \
                mock.patch.object(self.app, "_save_setting") as speichern, \
                mock.patch.object(APP.os, "startfile", create=True) as startfile:
            self._knopf("orbitplay.angebot_windows_portable")._command()
            self.assertTrue(_warten(lambda: self.app._t("orbitplay.status_abgebrochen") in self._texte()), self._texte())
            entpacker.assert_not_called()
            startfile.assert_not_called()
            speichern.assert_not_called()
            self.assertEqual([], os.listdir(ablage), "die geladene ZIP ist wieder weg")
            self.assertEqual([], os.listdir(ziel))

    @unittest.skipUnless(os.name == "nt", "die Windows-Eintraege gibt es nur unter Windows")
    def test_verweigert_ohne_alte_kopie_nennt_den_fehler(self) -> None:
        """Ohne alte Kopie laeuft dort nichts: Ein PermissionError (Virenscanner, Rechte) heisst nicht "erst beenden"."""
        texte, _entpacker = self._zip_lauf(alte_kopie=False, laeuft=False,
                                           entpacken={"side_effect": PermissionError(13, "Zugriff verweigert")})
        self.assertNotIn(self.app._t("orbitplay.status_erst_beenden"), texte)
        self.assertTrue(any("Zugriff verweigert" in t for t in texte), texte)

    def _sichtbare_balken(self) -> list:
        from ps5_validator.ui import fenster_pillen
        return [b for b in _suchen(self.seite, fenster_pillen.Progressbar) if b.winfo_manager()]

    def test_senden_zeigt_einen_laufenden_balken(self) -> None:
        """Nutzer 12.12.2026: Was im Hintergrund geschieht, soll man sehen - beim Senden ein Lauflicht."""
        frei = threading.Event()
        aus = kd.Uebersicht(adresse="192.0.2.7", staende=[kd.Stand(kd.dienst(op.DIENST), laeuft=True)])

        def _pruefen(_host):
            frei.wait(10)
            return aus

        self.assertEqual([], self._sichtbare_balken(), "ohne Arbeit steht kein Balken")
        with mock.patch.object(kd, "pruefen", side_effect=_pruefen), \
                mock.patch.object(self.app, "_konsole_ftp_bereit", return_value=False):
            self._knopf("orbitplay.btn_senden")._command()
            _WURZEL.update()
            try:
                balken = self._sichtbare_balken()
                self.assertEqual(1, len(balken))
                self.assertEqual("indeterminate", balken[0].cget("mode"))
            finally:
                frei.set()
            self.assertTrue(_warten(lambda: not self._sichtbare_balken()))

    @unittest.skipUnless(os.name == "nt", "die Windows-Eintraege gibt es nur unter Windows")
    def test_laden_zeigt_den_fortschritt_als_balken(self) -> None:
        """Beim Herunterladen mit Prozent, beim Lesen der Freigabe und Einrichten als Lauflicht; danach weg."""
        fassung = op.fassung_aus_datei(self.app._konsole_payload_datei(op.MUSTER))
        name = "OrbitPlay-%s-windows-x64.zip" % fassung
        inhalt = _zip({"Orbit Play/OrbitPlay.exe": b"MZ"})
        _abrufe, urlopen = self._laden_mit({name: inhalt}, _release_json(fassung, {name: inhalt}), "windows_portable")
        # Der Arbeitsfaden meldet sich nur bei laufender Hauptschleife (sonst verwirft tkinter den Rueckruf nach 1 s):
        # Er wartet deshalb auf "los", das erst unmittelbar vor _warten() faellt.
        los, weiter = threading.Event(), threading.Event()

        def _laden(anhang, ziel, oeffnen, fortschritt=None, abbruch=None):
            los.wait(10)
            fortschritt(50, 100)
            weiter.wait(10)
            Path(ziel).write_bytes(inhalt)

        with tempfile.TemporaryDirectory() as ziel, tempfile.TemporaryDirectory() as ablage, \
                mock.patch.object(op, "zielordner", return_value=ziel), \
                mock.patch.object(op, "download_ordner", return_value=ablage), \
                mock.patch.object(APP.urllib.request, "urlopen", side_effect=urlopen), \
                mock.patch.object(APP.programm_update, "laden", side_effect=_laden), \
                mock.patch.object(self.app, "_save_setting"), \
                mock.patch.object(APP.os, "startfile", create=True) as startfile:
            self._knopf("orbitplay.angebot_windows_portable")._command()
            _WURZEL.update()
            try:
                balken = self._sichtbare_balken()
                self.assertEqual(1, len(balken), "gleich nach dem Klick, noch vor dem Netz")
                self.assertEqual("indeterminate", balken[0].cget("mode"))
                los.set()
                self.assertTrue(_warten(lambda: [b for b in self._sichtbare_balken()
                                                 if b.cget("mode") == "determinate" and b.cget("value") == 50.0]),
                                [(b.cget("mode"), b.cget("value")) for b in self._sichtbare_balken()]
                                + self._texte())
            finally:
                los.set()
                weiter.set()
            self.assertTrue(_warten(lambda: startfile.called))
            self.assertEqual([], self._sichtbare_balken(), "nach dem Einrichten ist der Balken wieder weg")

    @unittest.skipUnless(os.name == "nt", "die Windows-Eintraege gibt es nur unter Windows")
    def test_falsche_pruefsumme_richtet_nichts_ein(self) -> None:
        fassung = op.fassung_aus_datei(self.app._konsole_payload_datei(op.MUSTER))
        name = "OrbitPlay-%s-windows-x64.zip" % fassung
        inhalt = _zip({"Orbit Play/OrbitPlay.exe": b"MZ"})
        _abrufe, urlopen = self._laden_mit({name: inhalt}, _release_json(fassung, {name: inhalt[:-1] + b"X"}),
                                           "windows_portable")
        with tempfile.TemporaryDirectory() as ziel, tempfile.TemporaryDirectory() as ablage, \
                mock.patch.object(op, "zielordner", return_value=ziel), \
                mock.patch.object(op, "download_ordner", return_value=ablage), \
                mock.patch.object(APP.urllib.request, "urlopen", side_effect=urlopen), \
                mock.patch.object(self.app, "_save_setting") as speichern, \
                mock.patch.object(APP.os, "startfile", create=True) as startfile:
            self._knopf("orbitplay.angebot_windows_portable")._command()
            self.assertTrue(_warten(lambda: any(t.startswith("Herunterladen oder Einrichten fehlgeschlagen")
                                                for t in self._texte())))
            startfile.assert_not_called()
            speichern.assert_not_called()
            self.assertEqual([], os.listdir(ziel))
            self.assertEqual([], os.listdir(ablage))


if __name__ == "__main__":
    unittest.main()
