# -*- coding: utf-8 -*-
"""Ein Spiel auf der PS5 starten - ueber websrv (27.09.2026), Ergebnis aus dem Kernel-Protokoll (05.12.2026).

Geprueft gegen einen kleinen HTTP-Server auf dem eigenen Rechner, der so
antwortet wie websrv (``src/websrv.c``, ``launch_request``, Tags v0.20 bis
v0.34): 400 ohne Kennung, 404 fuer einen Pfad, den der Server nicht kennt -
und 503 fuer **jede** Rueckgabe von ``sceSystemServiceLaunchApp`` ungleich 0.
An der Konsole gemessen am 05.12.2026 (FW 12.00, websrv 0.34): Sackboy
startete und lief, websrv antwortete 503; Worms Armageddon wurde abgelehnt,
ebenfalls 503. Das Ergebnis entscheidet deshalb das Kernel-Protokoll; ein
nachgebauter klogsrv schickt Zeilen aus diesen beiden Mitschnitten -
und beim Verbinden einen Verlauf, der nicht zaehlen darf.
"""
from __future__ import annotations

import http.server
import socket
import sys
import threading
import time
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import titelstart                  # noqa: E402

#: Aus dem Mitschnitt des abgelehnten Starts (Abbild-Titel ohne erreichbare Quelle, 05.12.2026).
WORMS = "\n".join((
    r"<118>[SceLncService] W:\Build\J03718123\vsh\shell\shell_core\lnc_service\lnc_manager.cpp(2643) "
    r"getAppLaunchedUser: LNC_ISOK::0x80940004",
    "<118>[AppDb][AppInfo] complementMetadataIdForReference()[4155]: Specified content does not exist! "
    "ret=[0x80f50005] TitleID=[PPSA20052] MetadataID=[%:external:]",
    "<118>[SceLncService] launchApp(PPSA20052)",
    r"<118>[SceLncService] W:\Build\J03718123\vsh\shell\shell_core\lnc_service\lnc_app_info.cpp(184) "
    r"query: LNC_CHECK::0x80940033 (m_is_pkg value is false)",
    r"<118>[SceLncService] W:\Build\J03718123\vsh\shell\shell_core\lnc_service\lnc_manager.cpp(497) "
    r"launchApp: LNC_ISOK::0x80940033",
    "<118>[SceShellUI] I/PSM.UI : SceneQ : Loaded[0.00msec] : LaunchFlow.PPSA20052 : LaunchFlow",
    "<118>[SceShellUI] I/PSM.UI : SceneQ : Loaded[0.00msec] : LaunchFlowError.PPSA20052 : Scene",
)) + "\n"

#: Aus dem Mitschnitt des gelungenen Starts (installiertes Paket, 05.12.2026) - websrv sagte dabei 503.
SACKBOY = "\n".join((
    "<118>[SceLncService] launchApp(PPSA01288)",
    "<118>[SceLncService] appType={SCE_LNC_APP_TYPE_BIG_APP} [] appVer={} contentVersion={01.014.000} "
    "appCategoryType={0x00000000}",
    r"<118>[SceLncService] W:\Build\J03718123\vsh\shell\shell_core\lnc_service\lnc_manager.cpp(2654) "
    r"getAppType: LNC_ISOK::0x80940004->0xffffffff",
    "<118>[Syscore App] createApp PPSA01288",
    "<118>[Syscore App] appParam: appType = 0, titleId = PPSA01288",
    "<118>[SceLncService] launchApp(NPXS40093)",
    "<118>[libSceSaveData] api_id: init, titleId=PPSA01288, installDir=, compiledSdkVer=0x01000050",
)) + "\n"

#: Ablehnung ohne Fehlerdialog im Mitschnitt - die Form vom 01.12.2026 (PS4-Abbild ohne param.json).
NUR_CODE = "\n".join((
    "<118>[SceLncService] launchApp(CUSA46987)",
    "<118>[SceLncService] mountApp0Dir failed",
    "<118>[SceLncService] launchApp: 0x80551618",
)) + "\n"


def _freier_port() -> int:
    """Ein Port, auf dem gerade sicher niemand lauscht."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class _Websrv:
    """Antwortet wie websrv; ``angefragt`` wird gesetzt, sobald der Start eintrifft."""

    def __init__(self, test: unittest.TestCase) -> None:
        angefragt = threading.Event()
        self.angefragt = angefragt

        class Handler(http.server.BaseHTTPRequestHandler):
            antwort = 503
            anfragen: list = []

            def do_GET(self) -> None:          # noqa: N802 - Name von http.server
                type(self).anfragen.append(self.path)
                angefragt.set()
                self.send_response(type(self).antwort)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *_a) -> None:
                pass

        self.handler = Handler
        self.server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        test.addCleanup(self.server.server_close)
        test.addCleanup(self.server.shutdown)


class _Klogsrv:
    """Ein klogsrv zum Mitlesen: beim Verbinden ``verlauf``, nach der Startanfrage ``neu``."""

    def __init__(self, test: unittest.TestCase, websrv: _Websrv, verlauf: str, neu: str) -> None:
        self.lauscher = socket.socket()
        self.lauscher.bind(("127.0.0.1", 0))
        self.lauscher.listen(1)
        self.port = self.lauscher.getsockname()[1]
        self.ende = threading.Event()
        self.verbunden = threading.Event()

        def dienen() -> None:
            try:
                verbindung, _ = self.lauscher.accept()
            except OSError:
                return
            self.verbunden.set()
            try:
                verbindung.sendall(verlauf.encode("utf-8"))
                if websrv.angefragt.wait(10) and neu:
                    time.sleep(0.05)
                    verbindung.sendall(neu.encode("utf-8"))
                self.ende.wait(15)
            except OSError:
                pass
            finally:
                verbindung.close()

        threading.Thread(target=dienen, daemon=True).start()
        test.addCleanup(self.lauscher.close)
        test.addCleanup(self.ende.set)


class TitelstartTests(unittest.TestCase):
    """Nur websrv, ohne Kernel-Protokoll (``klog_port=None``)."""

    def setUp(self) -> None:
        self.websrv = _Websrv(self)

    def _starten(self, antwort: int, kennung: str = "PPSA01325") -> tuple[str, str]:
        self.websrv.handler.antwort = antwort
        return titelstart.titel_starten("127.0.0.1", kennung, port=self.websrv.port, zeit=5, klog_port=None)

    def test_gestartet_und_die_anfrage_wie_websrv_sie_erwartet(self) -> None:
        self.assertEqual(titelstart.GESTARTET, self._starten(200)[0])
        self.assertEqual(["/launch?titleId=PPSA01325"], self.websrv.handler.anfragen)

    def test_503_ohne_kernel_protokoll_bleibt_offen(self) -> None:
        """websrv sagt 503 auch bei gelungenem Start - ohne klog ist das kein "abgelehnt" (bis 05.12.2026 schon)."""
        ergebnis, einzelheit = self._starten(503)
        self.assertEqual(titelstart.UNKLAR, ergebnis)
        self.assertIn("kein Kernel-Protokoll", einzelheit)

    def test_ein_webserver_ohne_launch(self) -> None:
        self.assertEqual(titelstart.UNBEKANNTER_PFAD, self._starten(404)[0])

    def test_andere_antworten_sind_fehler(self) -> None:
        for antwort in (400, 500):
            with self.subTest(antwort=antwort):
                ergebnis, einzelheit = self._starten(antwort)
                self.assertEqual(titelstart.FEHLER, ergebnis)
                self.assertIn(str(antwort), einzelheit)

    def test_kleinschreibung_wird_zur_kennung(self) -> None:
        self.assertEqual(titelstart.GESTARTET, self._starten(200, "cusa24767")[0])
        self.assertEqual(["/launch?titleId=CUSA24767"], self.websrv.handler.anfragen)

    def test_ohne_gueltige_kennung_geht_keine_anfrage_hinaus(self) -> None:
        for falsch in ("", "PPSA0132", "../etc", "PPSA01325&x=1"):
            with self.subTest(kennung=falsch):
                self.assertEqual(titelstart.FEHLER, self._starten(200, falsch)[0])
        self.assertEqual([], self.websrv.handler.anfragen)

    def test_nichts_lauscht(self) -> None:
        ergebnis, _einzelheit = titelstart.titel_starten(
            "127.0.0.1", "PPSA01325", port=_freier_port(), zeit=3, klog_port=None)
        self.assertEqual(titelstart.NICHT_ERREICHBAR, ergebnis)

    def test_ein_unmoeglicher_rechnername_ist_ein_fehler_keine_ausnahme(self) -> None:
        """Gesamtpruefung 08.12.2026: idna warf UnicodeError aus dem Faden, die Statuszeile blieb auf "Start laeuft"."""
        for name in ("ps5..local", ".ps5", "a" * 64 + ".local"):
            with self.subTest(name=name):
                ergebnis, einzelheit = titelstart.titel_starten(name, "PPSA01325", port=self.websrv.port, zeit=3,
                                                                klog_port=None)
                self.assertEqual(titelstart.FEHLER, ergebnis)
                self.assertIn(name, einzelheit)

    def test_steuerzeichen_in_der_adresse_sind_ein_fehler_keine_ausnahme(self) -> None:
        """gp5 R2U-4: ``HTTPConnection`` wirft schon im Konstruktor ``InvalidURL`` (Leerzeichen, Tab, NUL) - das flog aus dem
        Faden, die Statuszeile blieb auf "Start laeuft"."""
        for name in ("127.0.0 .1", "127.0.0.1\t", "127.0.0.1\x00", "ps5 .local"):
            with self.subTest(name=name):
                ergebnis, einzelheit = titelstart.titel_starten(name, "PPSA01325", port=self.websrv.port, zeit=3,
                                                                klog_port=None)
                self.assertEqual(titelstart.FEHLER, ergebnis)
                self.assertIn(name, einzelheit)
        self.assertEqual([], self.websrv.handler.anfragen)

    def test_klogsrv_fehlt(self) -> None:
        """Ein klog-Port ohne Lauscher bremst nicht und aendert nichts am offenen Ergebnis."""
        beginn = time.monotonic()
        ergebnis, einzelheit = titelstart.titel_starten("127.0.0.1", "PPSA01325", port=self.websrv.port, zeit=5,
                                                        klog_port=_freier_port(), klog_wartezeit=5)
        self.assertEqual((titelstart.UNKLAR, "HTTP 503, kein Kernel-Protokoll"), (ergebnis, einzelheit))
        self.assertLess(time.monotonic() - beginn, 3.0)


class KlogAuswertenTests(unittest.TestCase):
    """Die Zeilen der beiden Mitschnitte vom 05.12.2026."""

    def test_der_abgelehnte_start(self) -> None:
        self.assertEqual((titelstart.ABGELEHNT, "0x80940033"), titelstart.klog_auswerten(WORMS, "PPSA20052"))

    def test_der_gelungene_start(self) -> None:
        self.assertEqual((titelstart.GESTARTET, "createApp"), titelstart.klog_auswerten(SACKBOY, "ppsa01288"))

    def test_zeilen_eines_anderen_titels_sagen_nichts(self) -> None:
        self.assertIsNone(titelstart.klog_auswerten(SACKBOY, "PPSA20052"))
        self.assertIsNone(titelstart.klog_auswerten(WORMS, "PPSA01288"))
        self.assertIsNone(titelstart.klog_auswerten("", "PPSA01288"))

    def test_ein_code_allein_entscheidet_noch_nicht(self) -> None:
        """Ohne Fehlerdialog wartet titel_starten erst ab - es koennte noch ``createApp`` kommen."""
        self.assertIsNone(titelstart.klog_auswerten(NUR_CODE, "CUSA46987"))

    def test_der_code_gehoert_zur_startzeile_des_titels(self) -> None:
        """``launchApp: 0x…`` vor ``launchApp(<ID>)`` (ein frueherer Start) ist nicht der Code dieses Starts."""
        text = "<118>[SceLncService] launchApp: LNC_ISOK::0x80940033\n" + SACKBOY.replace("createApp", "xx")
        self.assertIsNone(titelstart.klog_auswerten(text, "PPSA01288"))


class MitKernelProtokollTests(unittest.TestCase):
    """websrv antwortet 503 wie an der Konsole; das Ergebnis kommt aus dem nachgebauten klogsrv."""

    def _starten(self, kennung: str, *, verlauf: str = "", neu: str = "", antwort: int = 503,
                 wartezeit: float = 3.0) -> tuple[tuple[str, str], float]:
        websrv = _Websrv(self)
        websrv.handler.antwort = antwort
        klog = _Klogsrv(self, websrv, verlauf, neu)
        beginn = time.monotonic()
        ergebnis = titelstart.titel_starten("127.0.0.1", kennung, port=websrv.port, zeit=5, klog_port=klog.port,
                                            klog_wartezeit=wartezeit)
        self.assertTrue(klog.verbunden.is_set(), "Das Kernel-Protokoll wurde nicht mitgelesen.")
        return ergebnis, time.monotonic() - beginn

    def test_gelungener_start_trotz_503(self) -> None:
        (ergebnis, einzelheit), dauer = self._starten("PPSA01288", neu=SACKBOY, wartezeit=10)
        self.assertEqual((titelstart.GESTARTET, "createApp"), (ergebnis, einzelheit))
        self.assertLess(dauer, 5.0, "Das Ergebnis stand fest, trotzdem wurde die ganze Zeit gewartet.")

    def test_abgelehnter_start_mit_code(self) -> None:
        (ergebnis, einzelheit), dauer = self._starten("PPSA20052", neu=WORMS, wartezeit=10)
        self.assertEqual((titelstart.ABGELEHNT, "0x80940033"), (ergebnis, einzelheit))
        self.assertLess(dauer, 5.0)

    def test_der_verlauf_beim_verbinden_zaehlt_nicht(self) -> None:
        """klogsrv schickt die letzten Minuten mit - ein frueherer Start desselben Titels ist keine Bestaetigung."""
        for kennung, verlauf in (("PPSA01288", SACKBOY), ("PPSA20052", WORMS)):
            with self.subTest(kennung=kennung):
                (ergebnis, einzelheit), _ = self._starten(kennung, verlauf=verlauf, wartezeit=1.0)
                # Seit 08.12.2026 (H1-4) eigene Kennung: klogsrv lief mit, die Oberflaeche raet dann nicht, ihn zu starten.
                self.assertEqual(titelstart.UNKLAR_KLOG, ergebnis)
                self.assertIn("ohne Ergebnis", einzelheit)

    def test_nur_ein_code_heisst_nach_der_wartezeit_abgelehnt(self) -> None:
        (ergebnis, einzelheit), dauer = self._starten("CUSA46987", neu=NUR_CODE, wartezeit=1.0)
        self.assertEqual((titelstart.ABGELEHNT, "0x80551618"), (ergebnis, einzelheit))
        self.assertGreaterEqual(dauer, 1.0)

    def test_das_kernel_protokoll_geht_vor_200(self) -> None:
        (ergebnis, einzelheit), _ = self._starten("PPSA20052", neu=WORMS, antwort=200)
        self.assertEqual((titelstart.ABGELEHNT, "0x80940033"), (ergebnis, einzelheit))

    def test_200_ohne_aussage_im_protokoll_bleibt_gestartet(self) -> None:
        (ergebnis, _), _ = self._starten("PPSA01325", neu="<118>irgendwas\n", antwort=200, wartezeit=0.5)
        self.assertEqual(titelstart.GESTARTET, ergebnis)

    def test_404_wartet_nicht_auf_das_protokoll(self) -> None:
        (ergebnis, _), dauer = self._starten("PPSA01288", neu=SACKBOY, antwort=404, wartezeit=10)
        self.assertEqual(titelstart.UNBEKANNTER_PFAD, ergebnis)
        self.assertLess(dauer, 5.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
