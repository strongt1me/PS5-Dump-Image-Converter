# -*- coding: utf-8 -*-
"""Fenster "Updates": ABBRECHEN wirkt auch, wenn der Server schweigt (30.12.2026).

Bis dahin sah nur ``Netz.laden`` zwischen zwei Bloecken nach dem Abbruch. Antwortete ein Server nicht, hielt er "Abbrechen" bis zur
Zeitgrenze fest (20 s). Hier laufen Pruefen und Holen gegen einen lokalen Server, der nach der Anfrage oder mitten im Strom schweigt.
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp10_netz")

from ps5_validator.ui import updates_fenster as uf          # noqa: E402
from ps5_validator.utils import ampr_updates                # noqa: E402
from ps5_validator.utils import werkzeug_updates as wu      # noqa: E402

from langsamserver import _Server                           # noqa: E402

#: So lange darf ein Abbruch hoechstens brauchen (Takt 0,2 s; Reserve fuer eine ausgelastete Maschine).
SCHNELL = 5.0


class AbbruchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = _Server()
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.stop.set()
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self) -> None:
        self.td = tempfile.TemporaryDirectory(prefix="gp10netz_")
        self.addCleanup(self.td.cleanup)
        self.basis = self.td.name
        self.abbruch = threading.Event()
        m = mock.patch.object(wu, "adresse_erlaubt", return_value=True)
        m.start()
        self.addCleanup(m.stop)

    def url(self, szenario: str) -> str:
        return "http://127.0.0.1:%d/%s/teil" % (self.port, szenario)

    def _messen(self, lauf) -> tuple[object, float]:
        """``lauf`` in einem Faden, Abbruch nach 0,5 s; gibt Ergebnis oder Ausnahme und die Zeit vom Abbruch bis zum Ende."""
        stand: dict = {}

        def arbeit() -> None:
            try:
                stand["erg"] = lauf()
            except BaseException as exc:  # noqa: BLE001
                stand["erg"] = exc

        faden = threading.Thread(target=arbeit, daemon=True)
        faden.start()
        time.sleep(0.5)
        self.assertTrue(faden.is_alive(), "der Lauf war schon vor dem Abbruch zu Ende: %r" % stand.get("erg"))
        beginn = time.monotonic()
        self.abbruch.set()
        faden.join(30)
        return stand.get("erg"), time.monotonic() - beginn

    def test_pruefen_endet_sofort_und_nimmt_den_gespeicherten_stand(self) -> None:
        w = wu.werkzeug("elfldr")
        speicher = {w.quelle: {"etag": "", "stand": "2026-12-01", "zeit": 1, "freigaben": []}}
        with mock.patch.object(wu, "adresse_der_quelle", return_value=self.url("spaet")):
            erg, dauer = self._messen(lambda: wu.pruefen([w], wu.bestand_lesen(lambda _n: "", self.basis), wu.Netz(), speicher,
                                                         abbruch=self.abbruch, frisch_sekunden=0))
        self.assertLess(dauer, SCHNELL)
        befunde, neuer = erg
        self.assertEqual(wu.MELDUNG_ABGEBROCHEN, befunde[0].meldung)
        self.assertEqual(speicher, neuer, "ein Abbruch veraendert den Zwischenspeicher nicht")

    def test_holen_endet_sofort_ohne_fehler_und_ohne_rest(self) -> None:
        w = wu.werkzeug("elfldr")
        for szenario in ("spaet", "stumm"):
            with self.subTest(szenario=szenario):
                self.abbruch = threading.Event()
                teil = wu.Teil("elfldr.elf", "elfldr_v9.elf", (wu.ORT_PAYLOADS,), self.url(szenario))
                befund = wu.Befund(werkzeug=w, status=wu.STATUS_NEU, neu="9", teile=(teil,))
                erg, dauer = self._messen(lambda b=befund: wu.holen([b], self.basis, wu.Netz(), abbruch=self.abbruch))
                self.assertLess(dauer, SCHNELL)
                self.assertTrue(erg.abgebrochen, erg)
                self.assertEqual(([], []), (erg.fehler, erg.abgelegt))
                self.assertEqual([], [n for _s, _u, namen in os.walk(self.basis) for n in namen if n.endswith(".teil")])

    def test_jeder_zugriff_der_klasse_hoert_auf_das_ereignis(self) -> None:
        aufrufe = {
            "bytes": lambda n: n.bytes(self.url("spaet")),
            "webseite": lambda n: n._webseite(self.url("spaet")),
            "spiegel": lambda n: n._spiegel_liste(),
            "laden": lambda n: n.laden(self.url("stumm"), os.path.join(self.basis, "x.teil")),
        }
        for name, aufruf in aufrufe.items():
            with self.subTest(name=name), mock.patch.object(wu, "SPIEGEL_ADRESSE", self.url("spaet")):
                self.abbruch = threading.Event()
                netz = wu.Netz()
                netz.abbruch_setzen(self.abbruch)
                erg, dauer = self._messen(lambda a=aufruf, n=netz: a(n))
                self.assertIsInstance(erg, wu.Abgebrochen)
                self.assertLess(dauer, SCHNELL)
                self.assertIsNone(netz._spiegel, "ein Abbruch ist keine Antwort des Spiegels")

    def test_ohne_ereignis_bleibt_ein_netzfehler_ein_netzfehler(self) -> None:
        with mock.patch.object(urllib.request, "urlopen", side_effect=OSError("weg")), self.assertRaises(OSError):
            wu.Netz().bytes("https://github.com/a/b")

    def test_der_abbruch_der_ampr_bibliotheken_ist_kein_fehler(self) -> None:
        post = uf._Postfach()
        post.abbruch.set()
        befund = wu.Befund(werkzeug=wu.werkzeug("elfldr"), status=wu.STATUS_NEU, neu="9",
                           ampr=(mock.Mock(adresse="https://github.com/a/b", beschriftung="AMPR 9"),))
        with mock.patch.object(ampr_updates, "holen", return_value=([], ["AMPR 9: getrennt"])), \
                mock.patch.object(post.abbruch, "is_set", side_effect=[False, True, True, True]):
            uf._holen_arbeit(post, wu.Netz(), self.basis, [befund], self.basis)
        art, ergebnis = post.z["fertig"]
        self.assertEqual("holen", art)
        self.assertTrue(ergebnis.abgebrochen)
        self.assertEqual(([], []), (ergebnis.fehler, post.z["zeilen"]))


if __name__ == "__main__":
    unittest.main()
