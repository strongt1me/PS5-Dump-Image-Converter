# -*- coding: utf-8 -*-
"""Kraken Mount auf der Konsole fragen (``kraken_api``, seit 25.12.2026) - gegen eine Attrappe auf 127.0.0.1.

Die Antworten sind nach dem Quelltext v0.6.3 (``web.rs``: ``api_state``, ``/api/settings``) gebaut.
"""
from __future__ import annotations

import http.server
import json
import os
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import konsole_dienste as kd        # noqa: E402
from ps5_validator.utils import kraken_api as ka             # noqa: E402

ZUSTAND = {"version": "0.6.3", "waiting": None, "games": [{"title_id": "PPSA00001", "version": "01.000.000"}], "running": []}
EINSTELLUNGEN = {"inject_ampr": True, "ampr_off": ["PPSA00002"], "overlay_off": []}


class StandTests(unittest.TestCase):

    def _fragen(self, zustand, einstellungen=EINSTELLUNGEN) -> "tuple[ka.Stand | None, list[str]]":
        gefragt: "list[str]" = []

        class _Antwort(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_a) -> None:
                pass

            def do_GET(self) -> None:  # noqa: N802
                gefragt.append(self.path)
                daten = {"/api/state": zustand, "/api/settings": einstellungen}.get(self.path)
                if daten is None:
                    self.send_error(404)
                    return
                koerper = daten if isinstance(daten, bytes) else json.dumps(daten).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Length", str(len(koerper)))
                self.end_headers()
                self.wfile.write(koerper)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Antwort)
        faden = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        faden.start()
        try:
            return ka.stand("127.0.0.1", port=server.server_port, zeitgrenze=5), gefragt
        finally:
            server.shutdown()
            server.server_close()
            faden.join(5)

    def test_fassung_und_einstellungen(self) -> None:
        stand, gefragt = self._fragen(ZUSTAND)
        self.assertEqual(ka.Stand("0.6.3", True, frozenset({"PPSA00002"})), stand)
        self.assertEqual(["/api/state", "/api/settings"], gefragt, "nur lesend, nur diese zwei Seiten")

    def test_wartet_es_bindet_es_nichts_ein(self) -> None:
        stand, gefragt = self._fragen(dict(ZUSTAND, waiting="shadowmount"))
        self.assertIsNone(stand)
        self.assertEqual(["/api/state"], gefragt)

    def test_ein_anderer_dienst_oder_unfug_ist_kein_kraken_mount(self) -> None:
        for antwort in ({"version": "1.0"}, {"version": 6, "games": []}, {"games": []}, [1], b"kein json", b"[" * 200000, None):
            with self.subTest(antwort=str(antwort)[:40]):
                self.assertIsNone(self._fragen(antwort)[0])

    def test_ohne_lesbare_einstellungen_wird_zur_ampr_emu_nichts_behauptet(self) -> None:
        for einstellungen in (None, b"kein json", {"inject_ampr": "ja", "ampr_off": 3}):
            with self.subTest(einstellungen=einstellungen):
                stand, _ = self._fragen(ZUSTAND, einstellungen)
                self.assertEqual("0.6.3", stand.fassung)
                self.assertFalse(stand.setzt_ampr("PPSA00001"))

    def test_nichts_erreichbar(self) -> None:
        self.assertIsNone(ka.stand(""))
        with http.server.HTTPServer(("127.0.0.1", 0), http.server.BaseHTTPRequestHandler) as server:
            port = server.server_port
        self.assertIsNone(ka.stand("127.0.0.1", port=port, zeitgrenze=2))

    def test_nie_ueber_den_proxy_des_systems(self) -> None:
        tot = {"http_proxy": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9", "no_proxy": "", "NO_PROXY": ""}
        with mock.patch.dict(os.environ, tot):
            self.assertIsNotNone(self._fragen(ZUSTAND)[0])

    def test_wann_es_seine_eigene_ng_einsetzt(self) -> None:
        stand = ka.Stand("0.6.3", True, frozenset({"PPSA00002"}))
        self.assertTrue(stand.setzt_ampr("PPSA00001"))
        self.assertFalse(stand.setzt_ampr("ppsa00002"), "in ampr_off")
        self.assertTrue(stand.setzt_ampr("PPSA00002", gepackt=True), "ein gepackter Ordner fragt ampr_off nicht")
        for ampr in (False, None):
            with self.subTest(ampr=ampr):
                self.assertFalse(ka.Stand("0.6.3", ampr).setzt_ampr("PPSA00001", gepackt=True))

    def test_der_port_ist_der_aus_dem_dienstkatalog(self) -> None:
        self.assertEqual([ka.STANDARD_PORT], [d.port for d in kd.KATALOG if d.schluessel == "kraken_mount"])


if __name__ == "__main__":
    unittest.main()
