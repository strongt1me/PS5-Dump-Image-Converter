# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 22.12.2026 - der Teil am Hauptmodul.

* H1  Favoriten ohne offenen Port: Laedt das Programm den ELF-Loader selbst, ist die Merkliste dieser Konsole leer
* H2  Laufendes Spiel: Der Port des Katalogs wird auch gefragt, wenn in den Einstellungen ein anderer steht
* H3  Pruefbericht: Bei einem PS4-Paket als Quelle steht nicht "Eingebaut wird: ..."
* H4  Ein Kopierwerkzeug, das gar nicht lief, gilt bei robocopy nicht als "1 = Dateien kopiert"
* H5  ``.exfat`` -> Dump-Ordner: Ein halb gefuellter Zielordner bekommt die Endung ``.unvollstaendig``
* H6  Das Aufraeumen alter Arbeitsordner laesst die eines anderen offenen Programmfensters stehen (``temp_instanzen``)
* H7  PatchDL auf der Konsole wird nie ueber den Proxy des Systems gerufen
* H8  Eine AMPR-Fassung kommt nur von GitHub und nie groesser als die Grenze in den Speicher
* H9  BACKPORT-Einbau, AMPR-EMU-Ordner und Packprofil: Ein schreibgeschuetztes Ziel bricht den Lauf nicht ab
"""
from __future__ import annotations

import ast
import http.server
import json
import os
import shutil
import stat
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

import pruefumgebung                                        # noqa: E402,F401
import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import konsole_dienste as kd        # noqa: E402
from ps5_validator.utils import payload_versand              # noqa: E402
from ps5_validator.utils import pkg_quelle                   # noqa: E402
from ps5_validator.utils import temp_instanzen as ti         # noqa: E402

GUI = APP.PS5ConverterGUI


def _t(schluessel: str, **w) -> str:
    return schluessel + ("|" + ",".join("%s=%s" % kv for kv in sorted(w.items())) if w else "")


def _gui() -> "APP.PS5ConverterGUI":
    """Ein Programmobjekt ohne Fenster: nur, was die gepruefte Methode braucht."""
    g = GUI.__new__(GUI)
    g._t = _t
    g._log = []
    g._append_to_log = g._log.append
    g.is_running = True
    return g


def _uebersicht(host: str, laufend=()) -> "kd.Uebersicht":
    return kd.Uebersicht(host, [kd.Stand(d, d.schluessel in set(laufend), False) for d in kd.KATALOG])


# ------------------------------------------------------------------------------------------------------------- H1
class FavoritenNachLoaderstartTests(unittest.TestCase):
    """A1-1: Die Merkliste ``konsole_favoriten_ohne_port`` leerte nur das Verbinden beim Programmstart."""

    IP = "10.0.0.9"

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.elf = os.path.join(self._tmp.name, "elfldr.elf")
        Path(self.elf).write_bytes(b"\x7fELF" + b"\0" * 60)
        self.g = _gui()
        self.einstellungen = {"konsole_favoriten_ohne_port": {self.IP: ["krakenmount"], "10.0.0.7": ["ftpsrv"]}}
        self.g._load_setting = lambda name, vorgabe=None: self.einstellungen.get(name, vorgabe)
        self.g._save_setting = self.einstellungen.__setitem__
        self.g._elfldr_payload_path = lambda: self.elf
        self.g._fmt_bytes = str
        self.gemeldet: list = []

    def _sicherstellen(self, vorher=("pldmgr",), port_schon_offen=False, oeffnet=True):
        ablage = types.SimpleNamespace(art=payload_versand.ABLAGE_VORHANDEN, pfad="/data/pldmgr/payloads/elfldr", grund="")
        nachher = _uebersicht(self.IP, ("pldmgr", "elfldr9021") if oeffnet or port_schon_offen else ("pldmgr",))
        with mock.patch.object(payload_versand, "elfldr_laden", return_value=ablage) as laden, \
                mock.patch.object(kd, "dienst_pruefen", return_value=(port_schon_offen, "")), \
                mock.patch.object(kd, "warten_bis_bereit", return_value=oeffnet), \
                mock.patch.object(kd, "pruefen", return_value=nachher):
            ergebnis = GUI._konsole_elfldr_sicherstellen(
                self.g, self.IP, _uebersicht(self.IP, vorher), {}, melden=lambda *a, **k: self.gemeldet.append(a[0]))
        return ergebnis, laden

    def _liste(self) -> dict:
        return dict(self.einstellungen["konsole_favoriten_ohne_port"])

    def test_laedt_das_programm_den_loader_ist_die_liste_dieser_konsole_leer(self) -> None:
        _ergebnis, laden = self._sicherstellen()
        laden.assert_called_once()
        self.assertIn("dienste.log_gestartet", self.gemeldet)
        self.assertEqual({"10.0.0.7": ["ftpsrv"]}, self._liste(), "nur diese Konsole - die andere behaelt ihre Liste")

    def test_lief_der_loader_schon_bleibt_die_liste(self) -> None:
        _ergebnis, laden = self._sicherstellen(vorher=("pldmgr", "elfldr9021"))
        laden.assert_not_called()
        self.assertEqual(["krakenmount"], self._liste()[self.IP])

    def test_oeffnet_der_port_nicht_bleibt_die_liste(self) -> None:
        self._sicherstellen(oeffnet=False)
        self.assertIn("dienste.log_kein_port", self.gemeldet)
        self.assertEqual(["krakenmount"], self._liste()[self.IP])

    def test_hat_ihn_inzwischen_jemand_anders_geladen_bleibt_die_liste(self) -> None:
        # Ein Autoloader der Konsole oder ein zweiter Faden: Dann hat nicht DIESER Aufruf den Neustart festgestellt.
        _ergebnis, laden = self._sicherstellen(port_schon_offen=True)
        laden.assert_not_called()
        self.assertEqual(["krakenmount"], self._liste()[self.IP])


# ------------------------------------------------------------------------------------------------------------- H2
class LaufendesSpielPortTests(unittest.TestCase):
    """A1-3: Stand in den Einstellungen ein anderer FTP-Port, blieb ftpsrv auf dem Port des Katalogs ungefragt."""

    def _fragen(self, eingestellt: int, laufend=(), spiele=None, uebersicht=True):
        g = _gui()
        g._ps5_ftp_port = lambda: eingestellt
        gefragt: list = []

        def _spiele(host, port=2121, zeit=2.0):
            gefragt.append(port)
            return list((spiele or {}).get(port, []))

        with mock.patch.object(kd, "laufende_spiele", _spiele):
            antwort = GUI._konsole_laufendes_spiel(g, "10.0.0.9", _uebersicht("10.0.0.9", laufend) if uebersicht else None)
        return antwort, gefragt

    def test_der_katalogport_wird_auch_bei_anderem_eingestellten_port_gefragt(self) -> None:
        katalog = kd.dienst("ftpsrv").port
        antwort, gefragt = self._fragen(1337, laufend=("ftpsrv",), spiele={katalog: ["PPSA01325"]})
        self.assertEqual("PPSA01325", antwort)
        self.assertEqual([1337, katalog], gefragt)

    def test_beide_ports_ergeben_eine_liste_ohne_doppelte(self) -> None:
        katalog = kd.dienst("ftpsrv").port
        antwort, _gefragt = self._fragen(1337, laufend=("ftpsrv",),
                                         spiele={katalog: ["PPSA01325"], 1337: ["PPSA01325", "CUSA00001"]})
        self.assertEqual("CUSA00001, PPSA01325", antwort)

    def test_ohne_ftpsrv_in_der_uebersicht_bleibt_es_wie_bisher(self) -> None:
        katalog = kd.dienst("ftpsrv").port
        self.assertEqual(("", []), self._fragen(katalog))                       # nichts gefragt: kostete nur die Zeitschranke
        self.assertEqual([1337], self._fragen(1337)[1])                         # ein eigener Port wird immer gefragt
        self.assertEqual([katalog], self._fragen(katalog, laufend=("ftpsrv",))[1])
        self.assertEqual([1337], self._fragen(1337, uebersicht=False)[1])       # ohne Uebersicht nur der eingestellte

    def test_ein_fehler_auf_einem_port_verdeckt_den_anderen_nicht(self) -> None:
        g = _gui()
        g._ps5_ftp_port = lambda: 1337
        katalog = kd.dienst("ftpsrv").port

        def _spiele(host, port=2121, zeit=2.0):
            if port == 1337:
                raise OSError("zu")
            return ["PPSA01325"]

        with mock.patch.object(kd, "laufende_spiele", _spiele):
            self.assertEqual("PPSA01325", GUI._konsole_laufendes_spiel(g, "10.0.0.9", _uebersicht("10.0.0.9", ("ftpsrv",))))
        self.assertNotEqual(1337, katalog)


# ------------------------------------------------------------------------------------------------------------- H3
class BerichtPs4PaketTests(unittest.TestCase):
    """A1-2: "Eingebaut wird: AMPR EMU" stand direkt vor "Ein PS4-Spiel bekommt keinen Einbau"."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.paket = os.path.join(self._tmp.name, "Spiel.PKG")
        Path(self.paket).write_bytes(b"\x7fCNT")

    def _bericht(self, plattform: str, einbau=("AMPR EMU", "PlayGo"), quelle=None) -> list:
        g = _gui()
        g._quellfakten_der_quelle = lambda src: None
        g._konsole_fw_bekannt = lambda: ""
        g._einbau_liste = lambda: list(einbau)
        g._pkg_quelle_lesen = lambda pfad: types.SimpleNamespace(plattform=plattform)
        g._quellbericht_schreiben(quelle or self.paket)
        return [z for z in g._log if z.startswith("bericht.einbau")]

    def test_bei_einem_ps4_paket_steht_nicht_was_eingebaut_wird(self) -> None:
        self.assertEqual([], self._bericht(pkg_quelle.PS4))

    def test_bei_einem_ps5_paket_steht_es_weiter_da(self) -> None:
        self.assertEqual(["bericht.einbau|liste=AMPR EMU, PlayGo"], self._bericht(pkg_quelle.PS5))

    def test_ohne_haken_steht_bei_beiden_nichts_eingebaut(self) -> None:
        for plattform in (pkg_quelle.PS4, pkg_quelle.PS5):
            with self.subTest(plattform=plattform):
                self.assertEqual(["bericht.einbau_nichts"], self._bericht(plattform, einbau=()))

    def test_ein_ordner_der_auf_pkg_endet_ist_kein_paket(self) -> None:
        ordner = os.path.join(self._tmp.name, "Dump.pkg")
        os.mkdir(ordner)
        self.assertEqual(["bericht.einbau|liste=AMPR EMU, PlayGo"], self._bericht(pkg_quelle.PS4, quelle=ordner))


# ------------------------------------------------------------------------------------------------------------- H4
class ProzessNichtGelaufenTests(unittest.TestCase):
    """A8-2: ``_run_subprocess_logged`` gab 1 zurueck, wenn der Prozess gar nicht lief - bei robocopy "Dateien kopiert"."""

    FEHLT = [os.path.join(tempfile.gettempdir(), "gibt_es_nicht_2212", "werkzeug.exe")]

    def test_ein_fehlendes_werkzeug_gibt_den_fehlwert(self) -> None:
        g = _gui()
        self.assertEqual(1, g._run_subprocess_logged(self.FEHLT, timeout=5))
        self.assertEqual(16, g._run_subprocess_logged(self.FEHLT, timeout=5, fehlwert=16))

    def test_die_zeitgrenze_gibt_den_fehlwert(self) -> None:
        g = _gui()
        schlaeft = [sys.executable, "-c", "import time; time.sleep(20)"]
        beginn = time.monotonic()
        self.assertEqual(16, g._run_subprocess_logged(schlaeft, timeout=1, line_callback=lambda _z: True, fehlwert=16))
        self.assertLess(time.monotonic() - beginn, 10.0)

    def test_ein_echter_rueckgabewert_bleibt_wie_er_ist(self) -> None:
        g = _gui()
        self.assertEqual(3, g._run_subprocess_logged([sys.executable, "-c", "raise SystemExit(3)"], timeout=30, fehlwert=16))

    def test_jeder_robocopy_aufruf_gibt_den_fehlwert_16_mit(self) -> None:
        baum = ast.parse(Path(APP.__file__).read_text(encoding="utf-8"))
        aufrufe = [k for k in ast.walk(baum) if isinstance(k, ast.Call)
                   and getattr(k.func, "attr", "") == "_run_subprocess_logged"
                   and k.args and isinstance(k.args[0], ast.Name) and k.args[0].id == "robo_cmd"]
        self.assertEqual(3, len(aufrufe), "robocopy-Aufrufe: bei einem neuen den Fehlwert nicht vergessen")
        for aufruf in aufrufe:
            with self.subTest(zeile=aufruf.lineno):
                werte = {w.arg: w.value for w in aufruf.keywords}
                self.assertIn("fehlwert", werte)
                self.assertEqual(16, werte["fehlwert"].value)


# ------------------------------------------------------------------------------------------------------------- H5
class ExfatZielordnerTests(unittest.TestCase):
    """A8-3: Scheiterte das Entpacken einer ``.exfat`` in einen Dump-Ordner, blieb der halbe Ordner unter seinem Namen."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.ziel = os.path.join(self._tmp.name, "ziel")
        os.mkdir(self.ziel)
        self.quelle = os.path.join(self._tmp.name, "Spiel.exfat")
        Path(self.quelle).write_bytes(b"\0" * 512)
        self.ordner = os.path.join(self.ziel, "Spiel")

    def _gui(self, laeuft: bool = True) -> "APP.PS5ConverterGUI":
        g = _gui()
        g.is_running = laeuft
        g.root = mock.Mock()
        g.status_label = mock.Mock()
        g.progress_engine = mock.Mock()
        g._set_status = lambda *a, **k: None
        g._ausgabe_stamm = lambda src, stamm, art: stamm
        g._exfat_namen_abgelehnt = False
        return g

    def _lauf(self, g, leser) -> bool:
        g._extract_exfat_to_folder_mkpfs = lambda *a, **k: leser(g, *a, **k)
        with mock.patch.object(APP, "IST_WINDOWS", False):          # der Ausweichweg ueber OSFMount endet dann sofort
            return g._mode_exfat_to_folder(self.quelle, self.ziel)

    def _halb(self, g, *a, **k) -> bool:
        """Der eigene Leser: leert den Zielordner, schreibt eine Datei und scheitert."""
        g._exfat_ziel_angefasst = True
        os.makedirs(self.ordner, exist_ok=True)
        Path(os.path.join(self.ordner, "eboot.bin")).write_bytes(b"halb")
        return False

    def test_ein_halber_zielordner_wird_gekennzeichnet(self) -> None:
        g = self._gui()
        self.assertFalse(self._lauf(g, self._halb))
        self.assertFalse(os.path.exists(self.ordner), "Der halbe Ordner traegt noch den Namen des Spiels")
        self.assertEqual(["Spiel.unvollstaendig"], os.listdir(self.ziel))
        self.assertIn("unpack.move_unvollstaendig|name=Spiel.unvollstaendig", g._log)

    def test_ein_leerer_zielordner_verschwindet(self) -> None:
        def _leer(g, *a, **k):
            g._exfat_ziel_angefasst = True
            os.makedirs(self.ordner, exist_ok=True)
            return False

        self.assertFalse(self._lauf(self._gui(), _leer))
        self.assertEqual([], os.listdir(self.ziel))

    def test_ein_arbeitsordner_des_laufs_wird_nicht_gekennzeichnet(self) -> None:
        """``.exfat`` -> ``.ffpfs``/``.ffpkg`` entpackt in einen eigenen Arbeitsordner, den der Aufrufer gleich wegraeumt: Der Satz "in
        ... umbenannt" waere dort falsch (Gegenlesen 22.12.2026)."""
        self.ziel = os.path.join(self.ziel, "ps5conv_exfat_ffpfs_a1b2c3d4")
        self.ordner = os.path.join(self.ziel, "Spiel")
        os.mkdir(self.ziel)
        g = self._gui()
        g._is_managed_temp_path = lambda pfad: "ps5conv_" in pfad
        self.assertFalse(self._lauf(g, self._halb))
        self.assertEqual(["Spiel"], os.listdir(self.ziel))
        self.assertFalse([z for z in g._log if "unvollstaendig" in z])

    @unittest.skipUnless(APP.IST_WINDOWS, "OSFMount gibt es nur unter Windows")
    def test_der_robocopy_weg(self) -> None:
        """Der Ausweichweg bis zum Kopieren, mit gestelltem OSFMount: Was geschieht mit einem Ordner, den es schon gab?"""
        def lauf(robocopy_da: bool, rc: int) -> "list[str]":
            for rest in os.listdir(self.ziel):
                shutil.rmtree(os.path.join(self.ziel, rest))
            os.mkdir(self.ordner)
            Path(os.path.join(self.ordner, "eboot.bin")).write_bytes(b"fertiger Dump von gestern")
            Path(self.quelle).write_bytes(b"x" * 64)
            g = self._gui()
            g._extract_exfat_to_folder_mkpfs = lambda *a, **k: False
            g._find_osfmount = lambda: "osfmount.exe"
            for name in ("_cleanup_stale_osfmounts", "_register_osf_mount", "_unregister_osf_mount"):
                setattr(g, name, lambda *a, **k: None)
            g._safe_dismount_drive = lambda *a, **k: True
            g._get_path_size = lambda ordner, **k: sum(p.stat().st_size for p in Path(ordner).rglob("*") if p.is_file())
            g._fmt_bytes = str
            fehlwerte = []

            def prozess(cmd, **k):
                fehlwerte.append(k.get("fehlwert"))
                if robocopy_da:
                    Path(os.path.join(self.ordner, "neu.bin")).write_bytes(b"halb")
                return rc
            g._run_subprocess_logged = prozess
            echt = os.path.exists
            fertig = types.SimpleNamespace(returncode=0, stdout="", stderr="")
            with mock.patch.object(APP.os.path, "exists", lambda p: True if len(str(p)) == 3 and str(p)[1] == ":" else echt(p)), \
                    mock.patch.object(APP.subprocess, "run", lambda *a, **k: fertig):
                self.assertFalse(g._mode_exfat_to_folder(self.quelle, self.ziel), g._log)
            self.assertEqual([16], fehlwerte, g._log)
            return sorted(os.listdir(self.ziel))

        self.assertEqual(["Spiel.unvollstaendig"], lauf(True, 8), "robocopy schrieb hinein und scheiterte")
        self.assertEqual(["Spiel"], lauf(False, 16), "robocopy lief nie - der Dump von gestern behaelt seinen Namen")
        self.assertEqual(["Spiel.unvollstaendig"], lauf(True, 16), "Zeitgrenze: Es wurde schon hineingeschrieben")

    def test_ein_unberuehrter_aelterer_ordner_bleibt_wie_er_ist(self) -> None:
        os.mkdir(self.ordner)
        Path(os.path.join(self.ordner, "eboot.bin")).write_bytes(b"fertiger Dump von gestern")

        def _frueh(g, *a, **k):                 # scheitert, bevor er den Zielordner anfasst (Engine fehlt, Quelle weg)
            g._exfat_ziel_angefasst = False
            return False

        self.assertFalse(self._lauf(self._gui(), _frueh))
        self.assertEqual(["Spiel"], os.listdir(self.ziel))
        self.assertEqual(b"fertiger Dump von gestern", Path(os.path.join(self.ordner, "eboot.bin")).read_bytes())

    def test_der_helfer_entfernt_nach_abbrechen_nur_einen_neuen_ordner(self) -> None:
        for neu, bleibt in ((True, False), (False, True)):
            with self.subTest(neu=neu):
                os.makedirs(self.ordner, exist_ok=True)
                Path(os.path.join(self.ordner, "eboot.bin")).write_bytes(b"halb")
                g = self._gui(laeuft=False)
                g._exfat_zielordner_nach_fehlschlag(self.ordner, neu)
                self.assertEqual(bleibt, os.path.isdir(self.ordner))
                self.assertEqual(["Spiel"] if bleibt else [], os.listdir(self.ziel), "nach Abbrechen kein Kennzeichen")

    def test_der_entpacker_merkt_sich_das_leeren_des_zielordners(self) -> None:
        quelle = Path(APP.__file__).read_text(encoding="utf-8")
        rumpf = quelle[quelle.index("    def _extract_exfat_to_folder_mkpfs("):]
        rumpf = rumpf[:rumpf.index("\n    def ", 10)]
        self.assertLess(rumpf.index("self._exfat_ziel_angefasst = False"), rumpf.index("self._exfat_namen_vorab_ablehnen("))
        self.assertLess(rumpf.index("self._exfat_ziel_angefasst = True"), rumpf.index("_rmtree_force(dest_path)"))


# ------------------------------------------------------------------------------------------------------------- H6
class ZweitesProgrammfensterTests(unittest.TestCase):
    """A8-1: Das Aufraeumen kannte nur den eigenen Prozess und loeschte den Arbeitsordner eines zweiten offenen Fensters."""

    ANDERER = 4_000_000_001                     # eine PID, die es nicht gibt - ihre "Startzeit" kommt aus der Attrappe

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="fenster_")
        self.addCleanup(self._tmp.cleanup)
        self.basis = self._tmp.name
        self.starts: "dict[int, float | None]" = {}
        echt = self.echte_startzeit = ti._startzeit
        flicken = mock.patch.object(ti, "_startzeit", lambda pid: self.starts[pid] if pid in self.starts else echt(pid))
        flicken.start()
        self.addCleanup(flicken.stop)

    def _ordner(self, name: str, alter_stunden: float) -> str:
        pfad = os.path.join(self.basis, name)
        os.makedirs(pfad)
        Path(os.path.join(pfad, "inhalt.bin")).write_bytes(b"x" * 16)
        zeitpunkt = time.time() - alter_stunden * 3600
        os.utime(pfad, (zeitpunkt, zeitpunkt))
        return pfad

    def _fremdes_fenster(self, gestartet_vor_stunden: float, lebt: bool = True) -> str:
        start = time.time() - gestartet_vor_stunden * 3600
        self.starts[self.ANDERER] = start if lebt else None
        datei = ti.eintragsdatei(self.basis, self.ANDERER)
        Path(datei).write_text('{"pid": %d, "start": %r}' % (self.ANDERER, start), encoding="utf-8")
        return datei

    def _sweep(self) -> None:
        g = _gui()
        g._get_runtime_temp_dir = lambda: self.basis
        GUI._sweep_stale_temp_dirs(g)

    def test_der_ordner_eines_anderen_offenen_fensters_bleibt(self) -> None:
        alt = self._ordner("ps5conv_bearbeiten_a1b2c3d4", 30)       # 30 h ohne Aenderung - entstanden ist er eben erst
        self._fremdes_fenster(48)
        self._sweep()
        self.assertTrue(os.path.isdir(alt))

    def test_ohne_anderes_fenster_wird_er_wie_bisher_entfernt(self) -> None:
        alt = self._ordner("ps5conv_bearbeiten_a1b2c3d4", 30)
        self._sweep()
        self.assertFalse(os.path.exists(alt))

    def test_ein_beendetes_fenster_schuetzt_nichts_und_sein_eintrag_verschwindet(self) -> None:
        alt = self._ordner("ps5conv_bearbeiten_a1b2c3d4", 30)
        datei = self._fremdes_fenster(48, lebt=False)
        self._sweep()
        self.assertFalse(os.path.exists(alt))
        self.assertFalse(os.path.exists(datei))

    def test_eine_neu_vergebene_pid_schuetzt_nichts(self) -> None:
        alt = self._ordner("ps5conv_bearbeiten_a1b2c3d4", 30)
        datei = self._fremdes_fenster(48)
        self.starts[self.ANDERER] = time.time() - 60                # dieselbe PID, aber ein anderer, juengerer Prozess
        self._sweep()
        self.assertFalse(os.path.exists(alt))
        self.assertFalse(os.path.exists(datei))

    def test_was_aelter_ist_als_das_andere_fenster_ist_ein_rest(self) -> None:
        alt = self._ordner("ps5conv_bearbeiten_a1b2c3d4", 30)
        self._fremdes_fenster(1)
        with mock.patch.object(ti, "entstanden", lambda pfad: time.time() - 30 * 3600):
            self._sweep()
        self.assertFalse(os.path.exists(alt))

    def test_der_start_raeumt_den_ordner_eines_anderen_fensters_nicht_ab(self) -> None:
        alt = self._ordner("ps5conv_bearbeiten_a1b2c3d4", 30)
        g = _gui()
        g._checkpoint_file_path = lambda: os.path.join(self.basis, "fehlt.json")
        g._temp_fallback_candidates = lambda *a, **k: [self.basis]
        g._is_managed_temp_path = lambda pfad: True
        ohne, _schluessel = g._collect_stale_temp_cleanup_candidates(24.0)
        self.assertEqual([os.path.abspath(alt)], [k["path"] for k in ohne], "Gegenrichtung: ohne anderes Fenster ein Kandidat")
        self._fremdes_fenster(48)
        mit, _schluessel = g._collect_stale_temp_cleanup_candidates(24.0)
        self.assertEqual([], mit)

    def test_auch_ein_ordner_aus_der_fortsetzungsdatei_bleibt(self) -> None:
        alt = self._ordner("ps5conv_bearbeiten_a1b2c3d4", 30)
        g = _gui()
        g._checkpoint_file_path = lambda: os.path.join(self.basis, "fortsetzen.json")
        Path(g._checkpoint_file_path()).write_text(json.dumps({"jobs": {
            "lauf": {"timestamp": time.time() - 30 * 3600, "game_dump_dir": alt, "state": "running", "mode": "pack"}}}), encoding="utf-8")
        g._temp_fallback_candidates = lambda *a, **k: [self.basis]
        g._is_managed_temp_path = lambda pfad: True
        ohne, schluessel = g._collect_stale_temp_cleanup_candidates(24.0)
        self.assertEqual((["checkpoint"], ["lauf"]), ([k["source"] for k in ohne], sorted(schluessel)), "Gegenrichtung")
        self._fremdes_fenster(48)
        mit, schluessel = g._collect_stale_temp_cleanup_candidates(24.0)
        self.assertEqual(([], []), (mit, sorted(schluessel)), "der Ordner und sein Eintrag gehoeren dem anderen Fenster")

    def test_fremde_dateien_mit_diesem_namen_stoeren_nicht(self) -> None:
        namen = [".ps5conv_fenster_\u00b2\u00b3.json", ".ps5conv_fenster_.json", ".ps5conv_fenster_x1.json"]
        for name in namen:
            Path(os.path.join(self.basis, name)).write_text("{}", encoding="utf-8")
        riese = Path(os.path.join(self.basis, ".ps5conv_fenster_99999999999999999999.json"))
        riese.write_text('{"start": 1.0}', encoding="utf-8")
        with mock.patch.object(ti, "_startzeit", self.echte_startzeit):
            self.assertEqual([], ti.fremde_starts(self.basis))
        self.assertFalse(riese.exists(), "diese Nummer kann kein Prozess tragen")
        self.assertEqual(sorted(namen), sorted(n for n in os.listdir(self.basis) if n.startswith(ti.ANFANG)))

    def test_ein_unlesbarer_eintrag_geht_mit_seinem_prozess(self) -> None:
        datei = Path(self._fremdes_fenster(48))
        datei.write_bytes(b"")
        self.assertEqual([self.starts[self.ANDERER]], ti.fremde_starts(self.basis), "der Prozess lebt: seine Startzeit zaehlt")
        self.starts[self.ANDERER] = None
        self.assertEqual([], ti.fremde_starts(self.basis))
        self.assertFalse(datei.exists())

    def test_ein_uhrsprung_macht_unter_linux_kein_fenster_fremd(self) -> None:
        datei = Path(self._fremdes_fenster(48))
        eingetragen = self.starts[self.ANDERER]
        datei.write_text(json.dumps({"pid": self.ANDERER, "start": eingetragen, "takte": "4711"}), encoding="utf-8")
        self.starts[self.ANDERER] = eingetragen - 3600               # die Uhr wurde zurueckgestellt
        with mock.patch.object(ti, "_starttakte", lambda pid: "4711"):
            self.assertEqual([eingetragen - 3600], ti.fremde_starts(self.basis), "derselbe Prozess; der fruehere Wert zaehlt")
        with mock.patch.object(ti, "_starttakte", lambda pid: "4712"):
            self.assertEqual([], ti.fremde_starts(self.basis), "andere Takte: die PID gehoert einem anderen Prozess")
        self.assertFalse(datei.exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "liest /proc")
    def test_die_takte_des_eigenen_prozesses(self) -> None:
        self.assertTrue(ti._starttakte(os.getpid()).isdigit())
        self.assertEqual("", ti._starttakte(self.ANDERER))

    def test_ein_fortgesetzter_lauf_schuetzt_seinen_aelteren_ordner(self) -> None:
        """Gegenlesen 22.12.2026: Der Ordner des abgebrochenen Laufs ist aelter als das Fenster, das ihn fortsetzt."""
        alt = self._ordner("ps5conv_exfat_a1b2c3d4", 30)
        entstanden = time.time() - 30 * 3600
        with mock.patch.dict(ti._EIGENE, {}, clear=True), mock.patch.dict(ti._SEIT, {}, clear=True), \
                mock.patch.object(ti.atexit, "register"), mock.patch.object(ti, "entstanden", lambda pfad: entstanden):
            self.assertTrue(ti.anmelden(self.basis))
            self.assertTrue(ti.fortgesetzt(alt))
            eintrag = json.loads(Path(ti.eintragsdatei(self.basis, os.getpid())).read_text(encoding="utf-8"))
            self.assertEqual(entstanden, eintrag["seit"])
            self.assertTrue(ti.anmelden(self.basis))
            self.assertEqual(eintrag, json.loads(Path(ti.eintragsdatei(self.basis, os.getpid())).read_text(encoding="utf-8")),
                             "ein spaeteres Anmelden nimmt den frueheren Zeitpunkt nicht zurueck")
            # dasselbe aus Sicht des anderen Fensters
            datei = Path(self._fremdes_fenster(1))
            datei.write_text(json.dumps({"pid": self.ANDERER, "start": self.starts[self.ANDERER], "seit": entstanden}), encoding="utf-8")
            self.assertEqual([entstanden], ti.fremde_starts(self.basis))
            self._sweep()
            self.assertTrue(os.path.isdir(alt))
            ti.abmelden()
            self.assertEqual({}, ti._SEIT)
        quelle = Path(APP.__file__).read_text(encoding="utf-8")
        self.assertIn("temp_instanzen.fortgesetzt(tmp_dir)", quelle[quelle.index("            tmp_dir = cp_tmp_dir\n"):][:200])

    def test_ein_geloeschter_eintrag_wird_neu_geschrieben(self) -> None:
        with mock.patch.dict(ti._EIGENE, {}, clear=True), mock.patch.object(ti.atexit, "register"):
            self.assertTrue(ti.anmelden(self.basis))
            datei = ti.eintragsdatei(self.basis, os.getpid())
            os.remove(datei)
            self.assertTrue(ti.anmelden(self.basis))
            self.assertTrue(os.path.isfile(datei))
            ti.abmelden()

    def test_jeder_weg_in_den_arbeitsordner_traegt_das_fenster_ein(self) -> None:
        """Gegenlesen 22.12.2026: Der Entpackordner eines Archivs entsteht nicht ueber ``_mkdtemp``."""
        quelle = Path(APP.__file__).read_text(encoding="utf-8")
        for anlegen in ('self._temp_ordner_anlegen("ps5conv_archiv_", basis)', 'self._mkdtemp(prefix="ps5conv_stage_", dir_path=tmp_dir)'):
            stellen = quelle.split(anlegen)[1:]
            self.assertTrue(stellen, anlegen)
            for danach in stellen:
                self.assertIn("temp_instanzen.anmelden(", danach[:200], anlegen)
        seite7 = (PROJEKT / "ps5_validator" / "ui" / "ps5_pkg_fenster.py").read_text(encoding="utf-8")
        self.assertEqual(2, seite7.count("temp_instanzen.anmelden("), "Extrahieren und der Ausweichordner des Baus")

    def test_anmelden_schreibt_einmal_und_abmelden_raeumt_auf(self) -> None:
        with mock.patch.dict(ti._EIGENE, {}, clear=True), mock.patch.object(ti.atexit, "register") as beim_ende:
            self.assertTrue(ti.anmelden(self.basis))
            datei = ti.eintragsdatei(self.basis, os.getpid())
            self.assertTrue(os.path.isfile(datei))
            erste = os.stat(datei).st_mtime_ns
            self.assertTrue(ti.anmelden(self.basis))
            self.assertEqual(erste, os.stat(datei).st_mtime_ns, "ein zweites Anmelden schreibt nicht noch einmal")
            beim_ende.assert_called_once_with(ti.abmelden)
            self.assertEqual([], ti.fremde_starts(self.basis), "der eigene Eintrag ist kein fremder")
            ti.abmelden()
            self.assertFalse(os.path.exists(datei))

    def test_der_eintrag_ist_fuer_die_betriebspruefung_kein_rest(self) -> None:
        from ps5_validator.utils import betriebsdiagnose as bd
        name = os.path.basename(ti.eintragsdatei(self.basis, 1234))
        self.assertEqual("", bd.rest_art(name))
        self.assertFalse(bd.ist_eigener_temp_name(name))

    def test_mkdtemp_traegt_das_fenster_im_arbeitsordner_ein_nicht_im_zielordner(self) -> None:
        ziel = os.path.join(self.basis, "Zielordner des Anwenders")
        os.mkdir(ziel)
        g = _gui()
        g._stale_temp_swept = True
        g._get_runtime_temp_dir = lambda *a, **k: self.basis
        g._temp_fallback_candidates = lambda bevorzugt, **k: [bevorzugt]
        g._is_temp_dir_usable = lambda pfad: (True, "")
        g._remember_exit_cleanup_path = lambda pfad: None
        with mock.patch.object(ti, "anmelden") as anmelden:
            g._mkdtemp(prefix="ps5conv_stage_")
            anmelden.assert_called_once_with(os.path.normpath(self.basis))
            anmelden.reset_mock()
            g._mkdtemp(prefix="ps5conv_stage_", dir_path=ziel)
            anmelden.assert_not_called()
            g._mkdtemp(prefix="ps5conv_unpack_", dir_path=self.basis)          # Ziel und Arbeitsordner sind derselbe Ordner
            anmelden.assert_called_once_with(os.path.normpath(self.basis))

    def test_das_bearbeiten_fenster_traegt_sich_ein(self) -> None:
        quelle = (PROJEKT / "ps5_validator" / "ui" / "abbild_bearbeiten_fenster.py").read_text(encoding="utf-8")
        stelle = quelle.index('temp_ordner_anlegen("ps5conv_bearbeiten_", basis)')
        self.assertIn("temp_instanzen.anmelden(basis)", quelle[stelle:stelle + 700])

    def test_mehrere_faeden_melden_nur_einmal_an(self) -> None:
        with mock.patch.dict(ti._EIGENE, {}, clear=True), mock.patch.object(ti.atexit, "register") as beim_ende:
            faeden = [threading.Thread(target=ti.anmelden, args=(self.basis,)) for _ in range(8)]
            for faden in faeden:
                faden.start()
            for faden in faeden:
                faden.join()
            self.assertEqual(1, beim_ende.call_count)
            ti.abmelden()


# ------------------------------------------------------------------------------------------------------------- H7
class PatchDlOhneProxyTests(unittest.TestCase):
    """k1-Hinweis: zwei Aufrufe an ``http://<Konsole>:12880`` gingen ueber ``urlopen``, also ueber den Proxy des Systems."""

    def setUp(self) -> None:
        self.rufe = rufe = []

        class _Konsole(http.server.BaseHTTPRequestHandler):
            def _antworten(self) -> None:
                self.rfile.read(int(self.headers.get("Content-Length") or 0))
                rufe.append((self.command, self.path))
                daten = json.dumps({"message": "queued"}).encode("ascii")
                self.send_response(200)
                self.send_header("Content-Length", str(len(daten)))
                self.end_headers()
                self.wfile.write(daten)

            do_GET = do_POST = _antworten

            def log_message(self, *_a) -> None:
                pass

        self.konsole = http.server.HTTPServer(("127.0.0.1", 0), _Konsole)
        threading.Thread(target=self.konsole.serve_forever, daemon=True).start()
        self.addCleanup(self.konsole.server_close)
        self.addCleanup(self.konsole.shutdown)

    def test_beide_aufrufe_gehen_an_die_konsole_nicht_an_den_proxy(self) -> None:
        g = _gui()
        g._cached_title_id = "PPSA01234"
        g._patch_status_var = types.SimpleNamespace(set=g._log.append)
        g._konsole_ip_var = lambda: types.SimpleNamespace(get=lambda: "127.0.0.1")
        g.root = types.SimpleNamespace(after=lambda _ms, ruf, *a: ruf(*a))
        echt = APP._oeffner_ohne_proxy
        port = self.konsole.server_address[1]

        def oeffner():
            # Die Methode nennt den festen Port 12880; hier steht die Attrappe auf einem freien.
            innen = echt()

            def oeffnen(ziel, timeout=None):
                if isinstance(ziel, str):
                    return innen.open(ziel.replace(":12880", ":%d" % port), timeout=timeout)
                ziel.full_url = ziel.full_url.replace(":12880", ":%d" % port)
                return innen.open(ziel, timeout=timeout)
            return types.SimpleNamespace(open=oeffnen)

        class _Faden:
            def __init__(self, target=None, **_k) -> None:
                self.start = target

        tot = "http://127.0.0.1:9"                                   # ein Proxy, den es nicht gibt
        with mock.patch.dict(os.environ, {"http_proxy": tot, "HTTP_PROXY": tot, "no_proxy": "", "NO_PROXY": ""}), \
                mock.patch.object(APP, "_oeffner_ohne_proxy", oeffner), mock.patch.object(APP.threading, "Thread", _Faden):
            g._patchdl_herunterladen()
        self.assertEqual([("GET", "/api/status"), ("POST", "/api/titles/PPSA01234/download")], self.rufe)
        self.assertIn("info_popup.patchdl_started", g._log[-1])
        self.assertIn("queued", g._log[-1])


# ------------------------------------------------------------------------------------------------------------- H8
class AmprLadenTests(unittest.TestCase):
    """k1-Hinweis: ``_ampr_lade_adresse`` las ohne Grenze und von jeder Adresse, die in der Antwort stand."""

    class _Antwort:
        def __init__(self, groesse: int) -> None:
            self.groesse = groesse

        def __enter__(self):
            return self

        def __exit__(self, *_a) -> bool:
            return False

        def read(self, menge: int = -1) -> bytes:
            return b"x" * (self.groesse if menge < 0 else min(menge, self.groesse))

    def _laden(self, adresse: str, groesse: int) -> bytes:
        with mock.patch.object(APP.urllib.request, "urlopen", lambda *_a, **_k: self._Antwort(groesse)), \
                mock.patch.object(GUI, "_AMPR_LADE_GRENZE", 1000):
            return _gui()._ampr_lade_adresse(adresse)

    def test_nur_von_github(self) -> None:
        for adresse in ("http://github.com/x", "https://github.com.boese.invalid/x", "file:///C:/x", "https://beispiel.invalid/a"):
            with self.subTest(adresse=adresse), self.assertRaises(APP.werkzeug_updates.LadeFehler) as fehler:
                self._laden(adresse, 10)
            self.assertEqual("wu_adresse", fehler.exception.art)
        for adresse in ("https://api.github.com/repos/a/b/releases", "https://github.com/a/b/releases/download/v1/c.sprx"):
            self.assertEqual(10, len(self._laden(adresse, 10)))

    def test_nie_mehr_als_die_grenze(self) -> None:
        self.assertEqual(1000, len(self._laden("https://github.com/a", 1000)))
        with self.assertRaises(APP.werkzeug_updates.LadeFehler) as fehler:
            self._laden("https://github.com/a", 1001)
        self.assertEqual("wu_zu_gross_ueber", fehler.exception.art)

    def test_die_quellen_des_programms_sind_erlaubt(self) -> None:
        for projekt, _lesen, _ng in GUI._AMPR_UPDATE_QUELLEN:
            self.assertTrue((APP.ampr_updates.ADRESSE % projekt).startswith(GUI._AMPR_LADE_ADRESSEN))
        self.assertTrue(APP.programm_update.ADRESSE.startswith(GUI._AMPR_LADE_ADRESSEN))


# ------------------------------------------------------------------------------------------------------------- H9
class SchreibgeschuetzteZieleTests(unittest.TestCase):
    """A7-2, Teil Hauptmodul: ``shutil.copy2`` auf eine schreibgeschuetzte Datei (Dump von einem schreibgeschuetzten Datentraeger)."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.t = Path(self._tmp.name)
        self.addCleanup(self._freigeben)                              # vor dem Entfernen des Ordners

    def _freigeben(self) -> None:
        for pfad in self.t.rglob("*"):
            if pfad.is_file():
                os.chmod(pfad, stat.S_IWRITE | stat.S_IREAD)

    def _datei(self, rel: str, inhalt: bytes, schutz: bool = False) -> Path:
        pfad = self.t / rel
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_bytes(inhalt)
        if schutz:
            os.chmod(pfad, stat.S_IREAD)
        return pfad

    def test_backport_einbau_ersetzt_eine_schreibgeschuetzte_bibliothek(self) -> None:
        g = _gui()
        param = b'{"titleId":"PPSA00000","requiredSystemSoftwareVersion":"0x1360000000000000","sdkVersion":"0x1360000000000000"}'
        spiel = self.t / "spiel"
        self._datei("spiel/sce_sys/param.json", param)
        ziel = self._datei("spiel/fakelib/libSceX.sprx", b"alt", schutz=True)
        quelle = self._datei("satz/4/libSceX.sprx", b"neue Bibliothek")
        g._load_setting = lambda _name, vorgabe=None: vorgabe
        g._tk_wert = lambda _name, vorgabe=None: 4 if _name == "backport_fw_var" else False
        g._set_status = lambda *_a, **_k: None
        g._backport_fakelib_basis = lambda: str(self.t / "satz")
        g._backport_fakelib_auswahl = lambda *_a: [str(quelle)]
        g._backport_fakelib_minimal = lambda: False
        g._fakelib_ordnername = lambda: "fakelib"
        for name in ("_backport_ziel_deckung_melden", "_backport_korrekturen_vorbereiten", "_backport_fremdlibs_klaeren",
                     "_backport_luecken_melden"):
            setattr(g, name, lambda *_a, **_k: None)
        g._backport_korrekturen_anwenden = lambda *_a, **_k: set()
        g._backport_nur_ps5 = lambda *_a, **_k: False
        self.assertTrue(g._integration_backport(str(spiel)), g._log)
        self.assertEqual(b"neue Bibliothek", ziel.read_bytes())
        self.assertFalse([z for z in g._log if "libs_failed" in z], g._log)
        self.assertNotIn(b"0x1360", (spiel / "sce_sys" / "param.json").read_bytes(), "der Lauf kam bis zur param.json")
        self.assertEqual(["libSceX.sprx"], os.listdir(ziel.parent), "keine Zwischendatei bleibt")

    def test_packprofil_ueber_die_kopie_des_vorigen_laufs(self) -> None:
        g = _gui()
        self._datei("Spiel/eboot.bin", b"x")
        self._datei("Spiel_ampr_pack.toml", b'workers = 2\n[[rule]]\naction = "loose"\ninclude = ["a/**"]\n', schutz=True)
        g._ampr_quelle_original = str(self.t / "Spiel")
        aus = str(self.t / "Spiel_ampr_pack")
        erstes = g._ampr_eigenes_profil_uebernehmen(aus)
        self.assertTrue(erstes, g._log)
        self.assertEqual(erstes, g._ampr_eigenes_profil_uebernehmen(aus), g._log)
        self.assertNotIn("ampr_pack.eigenes_profil_fehler", "\n".join(g._log))

    def test_kein_copy2_mehr_auf_diese_ziele(self) -> None:
        quelle = Path(APP.__file__).read_text(encoding="utf-8")
        for zeile in ("shutil.copy2(quelle, ziel_datei)", "shutil.copy2(emu_path / name, fakelib_path / name)",
                      "shutil.copy2(kandidat, ziel)"):
            self.assertNotIn(zeile, quelle)
        self.assertEqual(2, quelle.count("file_io.datei_kopieren(quelle, ziel_datei)"), "Einbau und Backport-Fenster")


if __name__ == "__main__":
    unittest.main()
