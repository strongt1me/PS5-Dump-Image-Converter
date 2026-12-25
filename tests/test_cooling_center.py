# -*- coding: utf-8 -*-
"""cooling_center: die Leitung der Bibliothek zum PS5 Cooling & System Center.

Geprueft wird gegen einen kleinen HTTP-Dienst auf 127.0.0.1 - keine Konsole, kein Netz. Die Antworten sind den
Quelltexten der App nachgebaut (Stand 2.16.0); was sich dort aendert, zeigt sich an der Konsole, nicht hier.
"""
import http.server
import json
import socket
import threading
import unittest

from ps5_validator.utils import cooling_center as cc


class _Dienst:
    """Ein HTTP-Dienst, der Anfragen aufzeichnet und aus einer Tabelle antwortet."""

    def __init__(self):
        self.anfragen = []          # (Methode, Pfad mit Query, Kopfzeilen klein, Koerper)
        self.antworten = {}         # (Methode, Pfad ohne Query) -> (Status, bytes | dict)
        dienst = self

        class Bearbeiter(http.server.BaseHTTPRequestHandler):
            def _antwort(self, methode):
                laenge = int(self.headers.get("Content-Length") or 0)
                koerper = self.rfile.read(laenge) if laenge else b""
                dienst.anfragen.append((methode, self.path, {k.lower(): v for k, v in self.headers.items()}, koerper))
                status, inhalt = dienst.antworten.get((methode, self.path.split("?")[0]), (404, {"ok": False}))
                roh = inhalt if isinstance(inhalt, bytes) else json.dumps(inhalt, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(roh)))
                self.end_headers()
                self.wfile.write(roh)

            def do_GET(self):  # noqa: N802
                self._antwort("GET")

            def do_POST(self):  # noqa: N802
                self._antwort("POST")

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Bearbeiter)
        self.port = self.server.server_address[1]
        self.faden = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.faden.start()

    def leitung(self):
        return cc.Leitung("127.0.0.1", self.port)

    def zu(self):
        self.server.shutdown()
        self.server.server_close()
        self.faden.join(timeout=5)


class _MitDienst(unittest.TestCase):
    def setUp(self):
        self.dienst = _Dienst()
        self.addCleanup(self.dienst.zu)
        self.leitung = self.dienst.leitung()


class LeitungTests(_MitDienst):
    def test_get_haengt_die_id_unveraendert_an(self):
        self.dienst.antworten[("GET", "/api/v1/title")] = (200, {"ok": True, "targets": []})
        self.assertEqual(self.leitung.holen("/api/v1/title", {"id": "PPSA01234"}), {"ok": True, "targets": []})
        methode, pfad, kopf, koerper = self.dienst.anfragen[0]
        self.assertEqual((methode, pfad, koerper), ("GET", "/api/v1/title?id=PPSA01234", b""))
        self.assertNotIn("origin", kopf)

    def test_post_ohne_koerper_traegt_content_length_null_und_keinen_origin(self):
        # Der Dienst kennt kein chunked und lehnt jeden POST mit fremdem Origin ab.
        self.dienst.antworten[("POST", "/api/v1/cancel")] = (200, {"ok": True})
        self.leitung.senden("/api/v1/cancel")
        methode, pfad, kopf, koerper = self.dienst.anfragen[0]
        self.assertEqual((methode, pfad, koerper), ("POST", "/api/v1/cancel", b""))
        self.assertEqual(kopf.get("content-length"), "0")
        self.assertNotIn("origin", kopf)
        self.assertNotIn("transfer-encoding", kopf)

    def test_post_mit_koerper_sendet_json(self):
        self.dienst.antworten[("POST", "/api/v1/library/close")] = (202, {"ok": True, "state": "closing"})
        self.assertEqual("closing", cc.beenden(self.leitung, "PPSA01234")["state"])
        methode, pfad, kopf, koerper = self.dienst.anfragen[0]
        self.assertEqual(("POST", "/api/v1/library/close"), (methode, pfad))
        self.assertEqual(json.loads(koerper), {"id": "PPSA01234"})
        self.assertEqual(kopf.get("content-type"), "application/json")
        self.assertEqual(kopf.get("content-length"), str(len(koerper)))

    def test_ablehnung_mit_status_200_ist_ein_fehler_mit_dem_satz_der_app(self):
        self.dienst.antworten[("GET", "/api/v1/library")] = (
            200, {"ok": False, "code": "busy", "message": "Es läuft schon ein Auftrag."})
        with self.assertRaises(cc.Fehler) as lage:
            cc.bibliothek(self.leitung)
        fehler = lage.exception
        self.assertEqual((fehler.kennung, fehler.code, fehler.status), ("abgelehnt", "busy", 200))
        self.assertEqual(fehler.text(), "Die Konsole meldet: Es läuft schon ein Auftrag.")
        self.assertTrue(fehler.erreichbar)

    def test_ablehnung_mit_409_behaelt_den_koerper(self):
        antwort = {"ok": False, "code": "other_running", "message": "Ein anderes Spiel läuft.",
                   "running": {"id": "CUSA00001", "name": "A"}, "target": {"id": "PPSA01234", "name": "B"}}
        self.dienst.antworten[("POST", "/api/v1/library/close")] = (409, antwort)
        with self.assertRaises(cc.Fehler) as lage:
            cc.beenden(self.leitung, "PPSA01234")
        self.assertEqual(lage.exception.code, "other_running")
        self.assertEqual(lage.exception.status, 409)
        self.assertEqual(lage.exception.antwort["running"]["id"], "CUSA00001")

    def test_ablehnung_ohne_satz_nennt_status_und_code(self):
        self.dienst.antworten[("GET", "/api/v1/library")] = (403, {"ok": False, "code": "forbidden"})
        with self.assertRaises(cc.Fehler) as lage:
            cc.bibliothek(self.leitung)
        self.assertEqual(lage.exception.kennung, "abgelehnt_ohne_text")
        self.assertIn("403", lage.exception.text())
        self.assertIn("forbidden", lage.exception.text())

    def test_fehlerseite_ohne_json(self):
        self.dienst.antworten[("GET", "/api/v1/library")] = (500, b"<html>kaputt</html>")
        with self.assertRaises(cc.Fehler) as lage:
            cc.bibliothek(self.leitung)
        self.assertEqual((lage.exception.kennung, lage.exception.status), ("abgelehnt_ohne_text", 500))

    def test_unlesbare_antwort(self):
        for roh in (b"<html>", b"[1, 2]"):
            with self.subTest(roh=roh):
                self.dienst.antworten[("GET", "/api/v1/library")] = (200, roh)
                with self.assertRaises(cc.Fehler) as lage:
                    cc.bibliothek(self.leitung)
                self.assertEqual(lage.exception.kennung, "antwort_unlesbar")

    def test_niemand_antwortet(self):
        with socket.socket() as frei:
            frei.bind(("127.0.0.1", 0))
            port = frei.getsockname()[1]
        with self.assertRaises(cc.Fehler) as lage:
            cc.Leitung("127.0.0.1", port).holen("/api/v1/status", zeit=3)
        self.assertEqual(lage.exception.kennung, "nicht_erreichbar")
        self.assertFalse(lage.exception.erreichbar)

    def test_zu_grosser_koerper_geht_nicht_auf_die_leitung(self):
        with self.assertRaises(cc.Fehler) as lage:
            self.leitung.senden("/api/v1/library/copy", {"id": "x" * (cc.KOERPER_GRENZE + 1)})
        self.assertEqual(lage.exception.kennung, "zu_gross")
        self.assertEqual(self.dienst.anfragen, [])

    def test_uebersetzter_satz(self):
        fehler = cc.Fehler("abgelehnt", text="voll")
        self.assertEqual(fehler.text({"abgelehnt": "The console reports: {text}"}), "The console reports: voll")
        self.assertEqual(fehler.text({}), "Die Konsole meldet: voll")

    def test_ipv6_adresse_bekommt_klammern(self):
        self.assertEqual(cc.Leitung("fe80::1", 8086).adresse("/api/v1/status"), "http://[fe80::1]:8086/api/v1/status")


class ZustandTests(_MitDienst):
    def _status(self, spiel):
        self.dienst.antworten[("GET", "/api/v1/status")] = (200, {"ok": True, "game": spiel})

    def test_laufendes_spiel(self):
        faelle = [
            ({"state": "läuft", "title_id": "ppsa01234"}, "PPSA01234"),
            ({"state": "pausiert", "title_id": "PPSA01234"}, "PPSA01234"),
            ({"state": "geladen", "title_id": "PPSA01234"}, "PPSA01234"),
            # Die ID des zuletzt gelaufenen Spiels bleibt stehen - "kein Spiel" zaehlt, nicht die ID.
            ({"state": "kein Spiel", "title_id": "PPSA01234"}, ""),
            ({"state": "unbekannt", "title_id": "PPSA01234"}, ""),
            ({"state": "läuft", "title_name": "Unbekannter Titel (0x1234)"}, ""),
            ({"title_id": "PPSA01234"}, "PPSA01234"),
            (None, ""),
        ]
        for spiel, soll in faelle:
            with self.subTest(spiel=spiel):
                self._status(spiel)
                self.assertEqual(cc.laufendes_spiel(self.leitung), soll)

    def test_stand_liest_liste_firmware_und_laufendes_spiel(self):
        self.dienst.antworten[("GET", "/api/v1/library")] = (
            200, {"ok": True, "console_fw": "12.00", "games": [{"title_id": "PPSA01234"}, "muell", None]})
        self._status({"state": "läuft", "title_id": "PPSA01234"})
        self.assertEqual(cc.stand(self.leitung),
                         {"spiele": [{"title_id": "PPSA01234"}], "laeuft": "PPSA01234", "fw": "12.00"})

    def test_stand_ohne_zustandsabfrage_gilt_als_kein_spiel(self):
        self.dienst.antworten[("GET", "/api/v1/library")] = (200, {"ok": True, "games": []})
        self.dienst.antworten[("GET", "/api/v1/status")] = (500, b"")
        self.assertEqual(cc.stand(self.leitung), {"spiele": [], "laeuft": "", "fw": ""})

    def test_stand_ohne_liste_ist_ein_fehler(self):
        self.dienst.antworten[("GET", "/api/v1/library")] = (500, b"")
        with self.assertRaises(cc.Fehler):
            cc.stand(self.leitung)


class ZuordnenTests(unittest.TestCase):
    SPIELE = [
        {"title_id": "PPSA01234", "format": "folder", "path": "/mnt/usb0/homebrew/PPSA01234-app"},
        {"title_id": "CUSA00001", "format": "pkg", "path": "/user/app/CUSA00001"},
        {"title_id": "PPSA05555", "format": "ffpfsc", "path": "/mnt/ext1/homebrew/Spiel.ffpfsc"},
        {"title_id": "PPSA07777", "format": "folder"},
    ]

    def test_ueber_den_pfad(self):
        self.assertIs(cc.zuordnen("/mnt/usb0/homebrew/ppsa01234-APP/", "", self.SPIELE), self.SPIELE[0])

    def test_ueber_die_id_bei_installiertem_paket(self):
        self.assertIs(cc.zuordnen("/irgendwo/anders", "cusa00001", self.SPIELE), self.SPIELE[1])

    def test_zweite_kopie_bekommt_die_kachel_der_ersten_nicht(self):
        # Dieselbe ID auf einem anderen Laufwerk: Verschieben und Loeschen wuerden sonst die erste Kopie treffen.
        self.assertIsNone(cc.zuordnen("/mnt/ext1/homebrew/PPSA01234-app", "PPSA01234", self.SPIELE))

    def test_kachel_ohne_pfad_gilt_ueber_die_id(self):
        self.assertIs(cc.zuordnen("/mnt/usb0/x", "PPSA07777", self.SPIELE), self.SPIELE[3])

    def test_einhaengepunkt_statt_datei(self):
        spiele = [{"title_id": "PPSA05555", "format": "ffpfsc", "path": "/mnt/shadowmnt/Spiel"}]
        self.assertIs(cc.zuordnen("/mnt/shadowmnt/Spiel/app0", "PPSA05555", spiele), spiele[0])

    def test_ohne_treffer(self):
        self.assertIsNone(cc.zuordnen("/mnt/usb0/x", "PPSA09999", self.SPIELE))
        self.assertIsNone(cc.zuordnen("/mnt/usb0/x", "", self.SPIELE))
        self.assertIsNone(cc.zuordnen("", "", self.SPIELE))


class MarkenTests(unittest.TestCase):
    def test_marken(self):
        faelle = [
            ({}, []),
            ({"disc": "in"}, [("marke_disc", {}, "neutral")]),
            ({"disc": "out"}, [("marke_disc_raus", {}, "backport")]),
            ({"install": {"pct": 37, "pending": True}}, [("marke_installiert_prozent", {"prozent": 37}, "backport")]),
            ({"install": {"pct": 100}}, []),
            ({"install": {"pct": "x"}}, []),
            ({"install": {}}, []),
            ({"dlc": [{"label": "A", "bytes": 1}, {"label": "B", "bytes": 2}]}, [("marke_dlc", {"zahl": 2}, "neutral")]),
            ({"dlc": []}, []),
            ({"dump": "done"}, [("marke_gedumpt", {}, "gedumpt")]),
            ({"dump": "unfinished"}, [("marke_unfertig", {}, "backport")]),
        ]
        for spiel, soll in faelle:
            with self.subTest(spiel=spiel):
                self.assertEqual(cc.marken(spiel), soll)

    def test_reihenfolge_und_saetze(self):
        marken = cc.marken({"disc": "in", "install": {"pct": 5}, "dlc": [{}], "dump": "done"})
        self.assertEqual([m[0] for m in marken],
                         ["marke_disc", "marke_installiert_prozent", "marke_dlc", "marke_gedumpt"])
        for kennung, werte, _art in marken:
            self.assertIn(kennung, cc.MELDUNGEN)
            self.assertNotIn("{", cc.satz(kennung, None, **werte))


class BeendenTests(_MitDienst):
    def test_der_stand_des_beendens(self):
        self.dienst.antworten[("GET", "/api/v1/library/close")] = (200, {"ok": True, "state": "failed", "message": "Nein."})
        self.assertEqual("Nein.", cc.beenden_stand(self.leitung)["message"])


class MeldungenTests(unittest.TestCase):
    def test_unerwartete_ausnahme(self):
        fehler = cc.unerwartet(KeyError("targets"))
        self.assertEqual(fehler.kennung, "antwort_unlesbar")
        self.assertIn("targets", fehler.text())
        self.assertTrue(fehler.erreichbar)
        self.assertIn("RuntimeError", cc.unerwartet(RuntimeError()).text(), "Ohne Text wenigstens die Art.")

    def test_jede_kennung_hat_einen_satz_mit_passenden_platzhaltern(self):
        import string
        for kennung, vorlage in cc.MELDUNGEN.items():
            with self.subTest(kennung=kennung):
                self.assertTrue(vorlage.strip())
                felder = {f for _t, f, _s, _c in string.Formatter().parse(vorlage) if f}
                self.assertLessEqual(felder, {"grund", "text", "status", "code", "prozent", "zahl"})


if __name__ == "__main__":
    unittest.main()
