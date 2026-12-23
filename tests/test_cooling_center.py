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
        self.dienst.antworten[("GET", "/api/v1/library/copy/plan")] = (200, {"ok": True, "targets": []})
        self.assertEqual(cc.kopierplan(self.leitung, "PPSA01234"), {"ok": True, "targets": []})
        methode, pfad, kopf, koerper = self.dienst.anfragen[0]
        self.assertEqual((methode, pfad, koerper), ("GET", "/api/v1/library/copy/plan?id=PPSA01234", b""))
        self.assertNotIn("origin", kopf)

    def test_post_ohne_koerper_traegt_content_length_null_und_keinen_origin(self):
        # Der Dienst kennt kein chunked und lehnt jeden POST mit fremdem Origin ab.
        self.dienst.antworten[("POST", "/api/v1/library/copy/cancel")] = (200, {"ok": True})
        cc.kopieren_abbrechen(self.leitung)
        methode, pfad, kopf, koerper = self.dienst.anfragen[0]
        self.assertEqual((methode, pfad, koerper), ("POST", "/api/v1/library/copy/cancel", b""))
        self.assertEqual(kopf.get("content-length"), "0")
        self.assertNotIn("origin", kopf)
        self.assertNotIn("transfer-encoding", kopf)

    def test_post_mit_koerper_sendet_json(self):
        self.dienst.antworten[("POST", "/api/v1/library/copy")] = (202, {"ok": True, "state": "scanning"})
        cc.kopieren(self.leitung, "PPSA01234", "/mnt/usb0", "homebrew")
        _methode, _pfad, kopf, koerper = self.dienst.anfragen[0]
        self.assertEqual(json.loads(koerper), {"id": "PPSA01234", "target": "/mnt/usb0", "mode": "homebrew"})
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

    def test_seitenadresse(self):
        self.assertEqual(cc.seitenadresse("10.0.0.7", "files"), "http://10.0.0.7:8086/?seite=files")
        self.assertEqual(cc.seitenadresse("10.0.0.7"), "http://10.0.0.7:8086/?seite=games")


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


class KnopfLageTests(unittest.TestCase):
    ORDNER = {"title_id": "PPSA01234", "format": "folder", "path": "/mnt/usb0/homebrew/PPSA01234", "smp": True,
              "mounted": True, "can_launch": True, "can_copy": True, "can_move": True, "can_convert": True,
              "can_unpack": False, "can_remount": True}
    PAKET = {"title_id": "CUSA00001", "format": "pkg", "path": "/user/app/CUSA00001", "smp": False,
             "can_launch": True, "can_copy": False, "can_move": False, "can_convert": False, "can_unpack": False,
             "can_remount": False}

    def test_eingehaengter_ordner_kann_alles(self):
        lage = cc.knopf_lage(self.ORDNER, laeuft=False)
        self.assertEqual(set(lage), {"start", *cc.APP_KNOEPFE})
        for name, (greift, _grund) in lage.items():
            with self.subTest(name=name):
                self.assertTrue(greift)

    def test_laufendes_spiel_sperrt_start_und_einhaengen(self):
        lage = cc.knopf_lage(self.ORDNER, laeuft=True)
        self.assertEqual(lage["start"], (False, "start_laeuft"))
        self.assertEqual(lage["einhaengen"], (False, "einhaengen_laeuft"))
        self.assertEqual(lage["aushaengen"], (False, "einhaengen_laeuft"))
        self.assertTrue(lage["kopieren"][0])
        self.assertTrue(lage["loeschen"][0])

    def test_nicht_eingehaengt_laesst_sich_nicht_aushaengen(self):
        lage = cc.knopf_lage(dict(self.ORDNER, mounted=False), laeuft=False)
        self.assertEqual(lage["einhaengen"], (True, "einhaengen_alt"))
        self.assertEqual(lage["aushaengen"], (False, "nicht_eingehaengt"))

    def test_installiertes_paket(self):
        lage = cc.knopf_lage(self.PAKET, laeuft=False)
        soll = {"start": (True, "start_ohne_link"), "kopieren": (False, "kopieren_pkg"),
                "verschieben": (False, "verschieben_pkg"), "konvertieren": (False, "konvertieren_pkg"),
                "ampr": (False, "ampr_pkg"), "loeschen": (True, ""), "pfad": (False, "pfad_pkg"),
                "einhaengen": (False, "einhaengen_pkg"), "aushaengen": (False, "einhaengen_pkg")}
        self.assertEqual(lage, soll)

    def test_ordner_ohne_shadowmountplus(self):
        lage = cc.knopf_lage(dict(self.ORDNER, smp=False, can_move=False, can_remount=False, mounted=False),
                             laeuft=False)
        self.assertEqual(lage["verschieben"], (False, "nur_smp"))
        self.assertEqual(lage["einhaengen"], (False, "nur_smp"))
        self.assertEqual(lage["aushaengen"], (False, "nur_smp"))

    def test_altes_shadowmountplus(self):
        lage = cc.knopf_lage(dict(self.ORDNER, can_remount=False), laeuft=False)
        self.assertEqual(lage["einhaengen"], (False, "einhaengen_alt"))

    def test_ohne_pfad(self):
        lage = cc.knopf_lage({"title_id": "PPSA01234", "format": "folder", "smp": True}, laeuft=False)
        self.assertEqual(lage["kopieren"], (False, "ohne_pfad"))
        self.assertEqual(lage["konvertieren"], (False, "ohne_pfad"))
        self.assertEqual(lage["ampr"], (False, "ohne_pfad"))
        self.assertEqual(lage["pfad"], (False, "ohne_pfad"))
        self.assertEqual(lage["start"], (False, "start_ohne_link"))

    def test_nur_entpacken_oeffnet_unter_konvertieren_das_entpackfenster(self):
        # An der Konsole gelesen (23.12.2026): Ein .ffpfsc meldet can_convert=false, can_unpack=true, und sein
        # Konvertierplan nennt kein Abbildformat. Die Karte der App oeffnet dort ihren Entpack-Dialog - hier das
        # Auftragsfenster "entpacken".
        abbild = dict(self.ORDNER, format="ffpfsc", can_convert=False, can_unpack=True)
        self.assertTrue(cc.knopf_lage(abbild, laeuft=False)["konvertieren"][0], "Der Knopf greift wie in der App.")
        self.assertEqual("entpacken", cc.konvertier_art(abbild))
        beides = dict(abbild, can_convert=True)
        self.assertTrue(cc.knopf_lage(beides, laeuft=False)["konvertieren"][0])
        self.assertEqual("konvertieren", cc.konvertier_art(beides), "Geht beides, oeffnet sich das Konvertierfenster.")
        self.assertEqual((False, "konvertieren_nicht"),
                         cc.knopf_lage(dict(abbild, can_unpack=False), laeuft=False)["konvertieren"])
        self.assertEqual("konvertieren", cc.konvertier_art(self.ORDNER))
        self.assertNotIn("konvertieren_nur_entpacken", cc.MELDUNGEN, "Den Grund gibt es nicht mehr.")

    def test_jeder_grund_hat_einen_satz(self):
        for spiel in (self.ORDNER, self.PAKET, {}, dict(self.ORDNER, smp=False, can_remount=False),
                      dict(self.ORDNER, can_convert=False, can_unpack=True)):
            for laeuft in (False, True):
                for name, (_greift, grund) in cc.knopf_lage(spiel, laeuft=laeuft).items():
                    with self.subTest(name=name, grund=grund):
                        if grund:
                            self.assertIn(grund, cc.MELDUNGEN)


class MarkenUndOrdnerTests(unittest.TestCase):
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

    def test_ordner_von(self):
        self.assertEqual(cc.ordner_von({"format": "folder", "path": "/mnt/usb0/homebrew/PPSA01234/"}),
                         "/mnt/usb0/homebrew/PPSA01234")
        self.assertEqual(cc.ordner_von({"format": "ffpfsc", "path": "/mnt/usb0/homebrew/Spiel.ffpfsc"}),
                         "/mnt/usb0/homebrew")
        self.assertEqual(cc.ordner_von({"format": "exfat", "path": "/Spiel.exfat"}), "/")
        self.assertEqual(cc.ordner_von({}), "")


class PlanTests(unittest.TestCase):
    def test_kopierziele(self):
        plan = {"targets": [
            {"mount": "/mnt/usb0", "label": "USB 0", "fs": "exfat", "free_bytes": 5000, "source_here": True,
             "homebrew": {"path": "/mnt/usb0/homebrew/A", "exists": True},
             "backup": {"path": "/mnt/usb0/backup/A", "exists": True, "unfinished": True}},
            {"mount": "/mnt/usb1", "fs": "fat32", "fat32_too_big": True, "homebrew": {"path": "/mnt/usb1/homebrew/A"}},
            {"mount": "/mnt/ext1", "enough_space": False, "kraken": {"path": "/mnt/ext1/kraken/A"}},
            {"mount": "/mnt/ext2", "homebrew": {"path": "/mnt/ext2/homebrew/A", "path_too_long": True},
             "kraken": {"path": ""}},
            {"label": "ohne Mount", "homebrew": {"path": "/x"}},
            "muell",
        ]}
        zeilen = cc.kopierziele(plan)
        self.assertEqual([(z["mount"], z["art"], z["geht"], z["grund"]) for z in zeilen], [
            ("/mnt/usb0", "homebrew", False, "ziel_gibt_es"),
            ("/mnt/usb0", "backup", True, ""),
            ("/mnt/usb1", "homebrew", False, "ziel_fat32"),
            ("/mnt/ext1", "kraken", False, "ziel_platz"),
            ("/mnt/ext2", "homebrew", False, "ziel_pfad_lang"),
        ])
        self.assertEqual(zeilen[0]["laufwerk"], "USB 0")
        self.assertEqual(zeilen[0]["frei"], 5000)
        self.assertTrue(zeilen[0]["hier"])
        self.assertTrue(zeilen[1]["fortsetzen"])
        self.assertEqual(zeilen[2]["laufwerk"], "/mnt/usb1")
        for zeile in zeilen:
            if zeile["grund"]:
                self.assertIn(zeile["grund"], cc.MELDUNGEN)

    def test_verschiebeziele(self):
        plan = {"destinations": [
            {"path": "/mnt/usb0/homebrew", "drive": "USB 0", "here": True},
            {"path": "/mnt/usb1/homebrew", "fat32_too_big": True},
            {"path": "/mnt/ext1/homebrew", "target_exists": True, "target": "/mnt/ext1/homebrew/A"},
            {"path": "/mnt/ext2/homebrew", "enough_space": False},
            {"path": "/data/homebrew", "drive": "Intern", "free_bytes": 9, "fs": "ufs", "exists": False},
            {"drive": "ohne Pfad"},
        ]}
        zeilen = cc.verschiebeziele(plan)
        self.assertEqual([z["neu"] for z in zeilen], [False, False, False, False, True],
                         "Nur ein ausdruecklich fehlender Ordner heisst: wird angelegt.")
        self.assertEqual([(z["pfad"], z["geht"], z["grund"]) for z in zeilen], [
            ("/mnt/usb0/homebrew", False, "ziel_hier"),
            ("/mnt/usb1/homebrew", False, "ziel_fat32"),
            ("/mnt/ext1/homebrew", False, "ziel_gibt_es"),
            ("/mnt/ext2/homebrew", False, "ziel_platz"),
            ("/data/homebrew", True, ""),
        ])
        self.assertEqual(zeilen[4]["laufwerk"], "Intern")
        self.assertEqual(zeilen[2]["ziel"], "/mnt/ext1/homebrew/A")
        for zeile in zeilen:
            if zeile["grund"]:
                self.assertIn(zeile["grund"], cc.MELDUNGEN)

    def test_entpackziele_sperren_den_ordner_des_abbilds_nicht(self):
        # Beim Entpacken entsteht der Dump-Ordner neben dem Abbild - "hier" ist dort kein Hindernis (so auch die Seite
        # der App: "Hier liegt das Spiel schon" gilt nur fuers Verschieben).
        plan = {"op": "unpack", "title_id": "PPSA01234", "destinations": [
            {"path": "/mnt/usb0/homebrew", "drive": "USB 0", "here": True, "exists": True,
             "target": "/mnt/usb0/homebrew/PPSA01234"},
            {"path": "/mnt/usb1/homebrew", "fat32_too_big": True},
            {"path": "/mnt/ext1/homebrew", "target_exists": True},
            {"path": "/mnt/ext2/homebrew", "enough_space": False},
            {"path": "/data/etaHEN/games", "drive": "Intern", "exists": False, "target": "/data/etaHEN/games/PPSA01234"},
        ]}
        zeilen = cc.entpackziele(plan)
        self.assertEqual([(z["pfad"], z["geht"], z["grund"]) for z in zeilen], [
            ("/mnt/usb0/homebrew", True, ""),
            ("/mnt/usb1/homebrew", False, "ziel_fat32"),
            ("/mnt/ext1/homebrew", False, "ziel_gibt_es"),
            ("/mnt/ext2/homebrew", False, "ziel_platz"),
            ("/data/etaHEN/games", True, ""),
        ])
        self.assertEqual(zeilen[0]["ziel"], "/mnt/usb0/homebrew/PPSA01234", "Die Zeile nennt den Ordner, der entsteht.")
        self.assertEqual([z["neu"] for z in zeilen], [False, False, False, False, True])
        self.assertEqual("ziel_hier", cc.verschiebeziele(plan)[0]["grund"], "Beim Verschieben sperrt derselbe Ordner.")

    def test_konvertierformate_nur_abbilder_in_fester_reihenfolge(self):
        plan = {"ops": ["fpkg", "ffpkg", "ps4pkg", "ffpfsc"], "ffpkg_error": "Dump unvollständig."}
        self.assertEqual(cc.konvertierformate(plan), [("ffpfsc", ""), ("ffpkg", "Dump unvollständig.")])
        self.assertEqual(cc.konvertierformate({}), [])

    def test_konvertierziele(self):
        plan = {"targets": [
            {"mount": "/mnt/usb0", "label": "USB 0", "fat32_too_big_ffpkg": True,
             "homebrew": {"ffpfsc": {"path": "/mnt/usb0/homebrew/A.ffpfsc"}, "ffpkg": {"path": "/mnt/usb0/homebrew/A.ffpkg"}},
             "backup": {"ffpfsc": {"path": "/mnt/usb0/backup/A.ffpfsc", "exists": True}}},
            {"mount": "/mnt/ext1",
             "kraken": {"ffpfsc": {"path": "/mnt/ext1/kraken/A.ffpfsc", "enough_space": False},
                        "exfat": {"path": "/mnt/ext1/kraken/A.exfat", "exists": True, "unfinished": True}}},
        ]}
        self.assertEqual([(z["mount"], z["art"], z["geht"], z["grund"]) for z in cc.konvertierziele(plan, "ffpfsc")], [
            ("/mnt/usb0", "homebrew", True, ""),
            ("/mnt/usb0", "backup", False, "ziel_gibt_es"),
            ("/mnt/ext1", "kraken", False, "ziel_platz"),
        ])
        self.assertEqual([(z["mount"], z["geht"], z["grund"]) for z in cc.konvertierziele(plan, "ffpkg")],
                         [("/mnt/usb0", False, "ziel_fat32")])
        exfat = cc.konvertierziele(plan, "exfat")
        self.assertEqual([(z["mount"], z["geht"], z["fortsetzen"]) for z in exfat], [("/mnt/ext1", True, True)])

    @staticmethod
    def _kopierplan_wie_gelesen(kennung: str) -> dict:
        """Ein Kopierplan in der Form, wie ihn die App 2.16.0 am 23.12.2026 an der Konsole nannte.

        "/user" ist der Speicher der Konsole. Der Plan fuehrt dort auch fuer ein PS4-Spiel alle drei Arten, und auf dem
        Laufwerk des Originals nennt er dessen eigenen Pfad als Ziel.
        """
        def laufwerk(mount: str, basis: str, **mehr) -> dict:
            return dict({"mount": mount, "base": basis, "enough_space": True, "fat32_too_big": False,
                         "homebrew": {"path": basis + "/homebrew/A.exfat", "exists": False, "unfinished": False},
                         "kraken": {"path": basis + "/Kraken-Games/A.exfat", "exists": False, "unfinished": False},
                         "backup": {"path": basis + "/PS5-Sicherung/Spiele/A.exfat", "exists": False}}, **mehr)
        plan = {"title_id": kennung, "source": "/mnt/usb0/homebrew/A.exfat",
                "targets": [laufwerk("/user", "/data"), laufwerk("/mnt/ext1", "/mnt/ext1"),
                            laufwerk("/mnt/usb0", "/mnt/usb0", source_here=True)]}
        plan["targets"][2]["homebrew"]["exists"] = True
        return plan

    def test_das_ziel_am_ort_des_originals_heisst_hier(self):
        zeilen = {(z["mount"], z["art"]): z for z in cc.kopierziele(self._kopierplan_wie_gelesen("PPSA01234"))}
        original = zeilen[("/mnt/usb0", "homebrew")]
        self.assertEqual((False, "ziel_hier"), (original["geht"], original["grund"]))
        self.assertTrue(zeilen[("/mnt/usb0", "backup")]["geht"], "Eine Sicherung daneben bleibt moeglich.")
        self.assertTrue(all(z["geht"] for (mount, _art), z in zeilen.items() if mount != "/mnt/usb0"),
                        "Ein PS5-Spiel darf auf jedes Laufwerk, auch in den Speicher der Konsole.")

    def test_ein_ps4_spiel_fuer_shadowmount_nur_auf_usb_oder_m2(self):
        # Erkannt an der Title-ID (CUSA...) oder an der Plattform aus der Spieleliste - wie die Seite der App.
        for kennung, plattform in (("CUSA01234", ""), ("PLJM01234", "PS4")):
            with self.subTest(kennung=kennung):
                zeilen = {(z["mount"], z["art"]): z
                          for z in cc.kopierziele(self._kopierplan_wie_gelesen(kennung), plattform)}
                intern = zeilen[("/user", "homebrew")]
                self.assertEqual((False, "ziel_ps4"), (intern["geht"], intern["grund"]))
                self.assertTrue(zeilen[("/user", "kraken")]["geht"], "Kraken Mount spielt PS4-Spiele von jedem Laufwerk.")
                self.assertTrue(zeilen[("/user", "backup")]["geht"], "Eine Sicherung haengt niemand ein.")
                self.assertTrue(zeilen[("/mnt/ext1", "homebrew")]["geht"], "Auf die M.2 darf es.")
        self.assertIn("ziel_ps4", cc.MELDUNGEN)
        self.assertTrue(cc.plan_ist_ps4({"ps4": True}), "Der Konvertierplan sagt es selbst.")
        self.assertFalse(cc.plan_ist_ps4({"title_id": "PPSA01234"}, "PS5"))

    def test_konvertierziele_ps4_abbild_und_laufwerk_ohne_platz(self):
        def laufwerk(mount: str, basis: str, **mehr) -> dict:
            return dict({"mount": mount, "enough_space": True,
                         "homebrew": {"ffpfsc": {"path": basis + "/homebrew/A.ffpfsc"}},
                         "kraken": {"ffpfsc": {"path": basis + "/Kraken-Games/A.ffpfsc"}},
                         "backup": {"ffpfsc": {"path": basis + "/PS5-Sicherung/Spiele/A.ffpfsc"}}}, **mehr)
        plan = {"title_id": "PPSA01234", "ps4": True,
                "targets": [laufwerk("/user", "/data"), laufwerk("/mnt/usb1", "/mnt/usb1"),
                            laufwerk("/mnt/ext1", "/mnt/ext1", enough_space=False)]}
        self.assertEqual([(z["mount"], z["art"], z["geht"], z["grund"]) for z in cc.konvertierziele(plan, "ffpfsc")], [
            ("/user", "homebrew", False, "ziel_ps4_abbild"),
            ("/user", "kraken", True, ""),
            ("/user", "backup", False, "ziel_ps4_abbild"),
            ("/mnt/usb1", "homebrew", True, ""), ("/mnt/usb1", "kraken", True, ""), ("/mnt/usb1", "backup", True, ""),
            ("/mnt/ext1", "homebrew", False, "ziel_platz"), ("/mnt/ext1", "kraken", False, "ziel_platz"),
            ("/mnt/ext1", "backup", False, "ziel_platz"),
        ])
        self.assertIn("ziel_ps4_abbild", cc.MELDUNGEN)
        ps5 = cc.konvertierziele(dict(plan, ps4=False), "ffpfsc")
        self.assertTrue(all(z["geht"] for z in ps5 if z["mount"] != "/mnt/ext1"),
                        "Ein PS5-Spiel darf in den Speicher der Konsole.")
        self.assertEqual("ziel_ps4_abbild", cc.konvertierziele(dict(plan, ps4=False), "ffpfsc", "PS4")[0]["grund"],
                         "Die Plattform aus der Spieleliste genuegt.")


class AuftragTests(_MitDienst):
    def test_loeschen_nennt_in_plan_und_start_dieselbe_art(self):
        # Der Start erwartet das "kind" der Plananfrage ("game"), nicht das der Planantwort ("smp", "installed" ...).
        self.dienst.antworten[("POST", "/api/v1/library/delete/plan")] = (
            200, {"ok": True, "kind": "smp", "can_delete": True, "confirm": "m" * 32})
        self.dienst.antworten[("POST", "/api/v1/library/delete")] = (202, {"ok": True, "state": "deleting"})
        plan = cc.loeschplan(self.leitung, "PPSA01234")
        cc.loeschen(self.leitung, "PPSA01234", plan["confirm"])
        self.assertEqual(json.loads(self.dienst.anfragen[0][3]), {"kind": "game", "id": "PPSA01234"})
        self.assertEqual(json.loads(self.dienst.anfragen[1][3]),
                         {"kind": "game", "id": "PPSA01234", "confirm": "m" * 32})

    def test_einhaengen_sendet_die_aktion(self):
        self.dienst.antworten[("POST", "/api/v1/library/remount")] = (200, {"ok": True, "message": "Eingehängt."})
        for aktion in cc.EINHAENGE_AKTIONEN:
            cc.einhaengen(self.leitung, "PPSA01234", aktion)
        self.assertEqual([json.loads(a[3])["action"] for a in self.dienst.anfragen], ["mount", "unmount", "remount"])

    def test_unbekannte_werte_gehen_nicht_auf_die_leitung(self):
        with self.assertRaises(ValueError):
            cc.einhaengen(self.leitung, "PPSA01234", "format")
        with self.assertRaises(ValueError):
            cc.kopieren(self.leitung, "PPSA01234", "/mnt/usb0", "irgendwas")
        with self.assertRaises(ValueError):
            cc.konvertieren(self.leitung, "PPSA01234", "fpkg", "/mnt/usb0", "homebrew")
        with self.assertRaises(ValueError):
            cc.konvertieren(self.leitung, "PPSA01234", "ffpfsc", "/mnt/usb0", "irgendwas")
        self.assertEqual(self.dienst.anfragen, [])

    def test_verschieben_und_konvertieren_senden_die_felder_des_dienstes(self):
        self.dienst.antworten[("POST", "/api/v1/library/storage")] = (202, {"ok": True})
        self.dienst.antworten[("POST", "/api/v1/library/convert")] = (202, {"ok": True})
        self.dienst.antworten[("POST", "/api/v1/library/convert/check")] = (200, {"ok": True, "can_start": True})
        self.dienst.antworten[("GET", "/api/v1/library/storage/plan")] = (200, {"ok": True})
        cc.verschieben(self.leitung, "PPSA01234", "/mnt/ext1/homebrew")
        cc.konvertieren_pruefen(self.leitung, "PPSA01234", "ffpfsc", "/mnt/usb0", "homebrew")
        cc.konvertieren(self.leitung, "PPSA01234", "ffpfsc", "/mnt/usb0", "homebrew")
        cc.verschiebeplan(self.leitung, "PPSA01234")
        self.assertEqual(json.loads(self.dienst.anfragen[0][3]),
                         {"id": "PPSA01234", "op": "move", "target": "/mnt/ext1/homebrew"})
        for nummer in (1, 2):
            self.assertEqual(json.loads(self.dienst.anfragen[nummer][3]),
                             {"id": "PPSA01234", "op": "ffpfsc", "target": "/mnt/usb0", "mode": "homebrew"})
        self.assertEqual(self.dienst.anfragen[3][1], "/api/v1/library/storage/plan?id=PPSA01234&op=move")

    def test_entpacken_fragt_und_startet_mit_op_unpack_und_laesst_das_abbild_liegen(self):
        self.dienst.antworten[("GET", "/api/v1/library/storage/plan")] = (200, {"ok": True, "op": "unpack"})
        self.dienst.antworten[("POST", "/api/v1/library/storage")] = (202, {"ok": True, "state": "preparing"})
        cc.entpackplan(self.leitung, "PPSA01234")
        cc.entpacken(self.leitung, "PPSA01234", "/mnt/ext1/homebrew")
        self.assertEqual(self.dienst.anfragen[0][:2], ("GET", "/api/v1/library/storage/plan?id=PPSA01234&op=unpack"))
        # Genau diese drei Felder: Mit "orig_after" oder "delete_source" loeschte die App das Abbild danach.
        self.assertEqual(json.loads(self.dienst.anfragen[1][3]),
                         {"id": "PPSA01234", "op": "unpack", "target": "/mnt/ext1/homebrew"})

    def test_jede_auftragsart_hat_stand_und_abbruch(self):
        self.assertEqual(set(cc.AUFTRAEGE), {"kopieren", "verschieben", "entpacken", "konvertieren", "loeschen"})
        self.assertIsNone(cc.AUFTRAEGE["loeschen"]["abbrechen"])          # die App kann ein Loeschen nicht abbrechen
        pfade = {"kopieren": "/api/v1/library/copy", "verschieben": "/api/v1/library/storage",
                 "entpacken": "/api/v1/library/storage",
                 "konvertieren": "/api/v1/library/convert", "loeschen": "/api/v1/library/delete"}
        for art, pfad in pfade.items():
            with self.subTest(art=art):
                self.dienst.antworten[("GET", pfad)] = (200, {"ok": True, "state": "idle"})
                self.assertEqual(cc.AUFTRAEGE[art]["stand"](self.leitung)["state"], "idle")
                self.assertEqual(self.dienst.anfragen[-1][:2], ("GET", pfad))
                if cc.AUFTRAEGE[art]["abbrechen"] is not None:
                    self.dienst.antworten[("POST", pfad + "/cancel")] = (200, {"ok": True})
                    cc.AUFTRAEGE[art]["abbrechen"](self.leitung)
                    self.assertEqual(self.dienst.anfragen[-1][:2], ("POST", pfad + "/cancel"))


class EinwandTests(unittest.TestCase):
    """Die Vorpruefung von "Konvertieren" und unerwartete Ausnahmen - als ``Fehler``, den die Oberflaeche zeigen kann."""

    def test_pruefung_ohne_einwand(self):
        self.assertIsNone(cc.pruefung_einwand({"checks": [{"level": "ok", "text": "Platz reicht."},
                                                          {"level": "warn", "text": "Dauert lange."}],
                                               "can_start": True}))
        self.assertIsNone(cc.pruefung_einwand({}))

    def test_harter_mangel_nennt_die_saetze_der_app(self):
        fehler = cc.pruefung_einwand({"checks": [{"level": "error", "text": "Zu wenig Platz."},
                                                 {"level": "warn", "text": "Dauert lange."},
                                                 {"level": "error", "text": "FAT32."}, "kaputt"],
                                      "can_start": False})
        self.assertEqual((fehler.kennung, fehler.code), ("abgelehnt", "convert_check"))
        self.assertEqual(fehler.text(), "Die Konsole meldet: Zu wenig Platz. FAT32.")
        self.assertEqual(fehler.text({"abgelehnt": "The console reports: {text}"}),
                         "The console reports: Zu wenig Platz. FAT32.")

    def test_verbot_ohne_satz_hat_einen_eigenen(self):
        for pruefung in ({"can_start": False}, {"checks": [{"level": "error"}]},
                         {"checks": [{"level": "error", "text": "  "}], "can_start": True}):
            with self.subTest(pruefung=pruefung):
                fehler = cc.pruefung_einwand(pruefung)
                self.assertEqual(fehler.kennung, "pruefung_verbietet")
                self.assertEqual(fehler.text(), cc.MELDUNGEN["pruefung_verbietet"])
                self.assertNotIn("can_start", fehler.text())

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


class AuftragsstandTests(unittest.TestCase):
    def test_ruht(self):
        for antwort in ({}, {"state": "idle"}):
            for art in cc.AUFTRAEGE:
                with self.subTest(art=art, antwort=antwort):
                    stand = cc.auftragsstand(art, antwort)
                    self.assertTrue(stand["ruht"])
                    self.assertEqual(stand["ende"], "")

    def test_kopieren_zaehlt_schreiben_und_pruefen_je_zur_haelfte(self):
        stand = cc.auftragsstand("kopieren", {"state": "copying", "total_bytes": 1000, "done_bytes": 1000,
                                              "checked_bytes": 500, "bytes_per_s": 77, "eta_s": 12})
        self.assertEqual((stand["prozent"], stand["gesamt"], stand["tempo"], stand["rest"]), (75.0, 1000, 77, 12))
        self.assertFalse(stand["ruht"])

    def test_beim_nachpruefen_zaehlt_das_zurueckgelesene(self):
        # An der Konsole gelesen (23.12.2026): Nach dem Kopieren stand im Fenster "51 % - 323.0 MiB von 323.0 MiB".
        schreibt = cc.auftragsstand("kopieren", {"state": "copying", "total_bytes": 1000, "done_bytes": 400})
        self.assertEqual((schreibt["prueft"], schreibt["erledigt"]), (False, 400))
        liest = cc.auftragsstand("kopieren", {"state": "copying", "total_bytes": 1000, "done_bytes": 1000,
                                              "checked_bytes": 20})
        self.assertEqual((liest["prueft"], liest["erledigt"], liest["gesamt"], liest["prozent"]),
                         (True, 20, 1000, 51.0))
        fertig = cc.auftragsstand("kopieren", {"state": "done", "total_bytes": 1000, "done_bytes": 1000,
                                               "checked_bytes": 1000})
        self.assertEqual((fertig["prueft"], fertig["erledigt"]), (False, 1000))
        wandelt = cc.auftragsstand("konvertieren", {"state": "verifying", "total_bytes": 400, "done_bytes": 400,
                                                    "check_total_bytes": 100, "check_done_bytes": 50})
        self.assertEqual((wandelt["prueft"], wandelt["erledigt"], wandelt["gesamt"]), (True, 50, 100))
        for art in ("verschieben", "entpacken", "loeschen"):
            with self.subTest(art=art):
                self.assertFalse(cc.auftragsstand(art, {"state": "transferring", "total_bytes": 9})["prueft"])

    def test_entpacken_liest_den_stand_wie_verschieben(self):
        stand = cc.auftragsstand("entpacken", {"state": "transferring", "operation": "unpack", "progress_percent": 12.5,
                                               "total_bytes": 800, "processed_bytes": 100,
                                               "speed_bytes_per_second": 7})
        self.assertEqual((stand["prozent"], stand["erledigt"], stand["gesamt"], stand["tempo"]), (12.5, 100, 800, 7))
        self.assertEqual(cc.auftragsstand("entpacken", {"state": "completed"})["ende"], "fertig")

    def test_ein_abbruch_traegt_den_englischen_rest_von_shadowmountplus_nicht_weiter(self):
        # An der Konsole gelesen (23.12.2026): Nach "Abbrechen" meldet der Auftrag result_error "Operation canceled".
        stand = cc.auftragsstand("verschieben", {"state": "cancelled", "result_error": "Operation canceled"})
        self.assertEqual((stand["ende"], stand["fehler"]), ("abgebrochen", ""))
        gescheitert = cc.auftragsstand("verschieben", {"state": "failed", "result_error": "Permission denied"})
        self.assertEqual(gescheitert["fehler"], "Permission denied", "Ein echter Fehler bleibt stehen.")

    def test_verschieben(self):
        self.assertEqual(cc.auftragsstand("verschieben", {"state": "running", "progress_percent": 42.5})["prozent"], 42.5)
        self.assertEqual(cc.auftragsstand("verschieben", {"state": "running", "total_bytes": 200,
                                                          "processed_bytes": 50})["prozent"], 25.0)
        self.assertEqual(cc.auftragsstand("verschieben", {"state": "completed"})["ende"], "fertig")

    def test_konvertieren_ohne_prozentfeld(self):
        schreibt = cc.auftragsstand("konvertieren", {"state": "writing", "total_bytes": 400, "done_bytes": 200})
        prueft = cc.auftragsstand("konvertieren", {"state": "verifying", "total_bytes": 400, "done_bytes": 400,
                                                   "check_total_bytes": 100, "check_done_bytes": 50})
        sucht = cc.auftragsstand("konvertieren", {"state": "scanning"})
        self.assertEqual((schreibt["prozent"], prueft["prozent"], sucht["prozent"]), (25.0, 75.0, None))
        self.assertFalse(sucht["ruht"])

    def test_loeschen(self):
        self.assertEqual(cc.auftragsstand("loeschen", {"state": "deleting", "percent": 30})["prozent"], 30.0)
        self.assertEqual(cc.auftragsstand("loeschen", {"state": "deleting", "bytes_total": 10,
                                                       "bytes_done": 5})["prozent"], 50.0)

    def test_ende(self):
        self.assertEqual(cc.auftragsstand("kopieren", {"state": "done"})["prozent"], 100.0)
        fehler = cc.auftragsstand("konvertieren", {"state": "failed", "error": "Platte voll."})
        self.assertEqual((fehler["ende"], fehler["fehler"]), ("fehler", "Platte voll."))
        self.assertEqual(cc.auftragsstand("kopieren", {"state": "cancelled"})["ende"], "abgebrochen")

    def test_prozent_bleibt_zwischen_0_und_100(self):
        self.assertEqual(cc.auftragsstand("loeschen", {"state": "deleting", "percent": 250})["prozent"], 100.0)
        self.assertEqual(cc.auftragsstand("loeschen", {"state": "deleting", "percent": -3})["prozent"], 0.0)


class GroesseTests(unittest.TestCase):
    def test_groesse_text(self):
        faelle = [(0, "0 B"), (734, "734 B"), (1024, "1.0 KiB"), (13 * 1024 * 1024, "13.0 MiB"),
                  (int(61.8 * 1024 ** 3), "61.8 GiB"), (5 * 1024 ** 5, "5120.0 TiB"), (None, "0 B"), ("x", "0 B"),
                  (-5, "0 B")]
        for zahl, soll in faelle:
            with self.subTest(zahl=zahl):
                self.assertEqual(cc.groesse_text(zahl), soll)


if __name__ == "__main__":
    unittest.main()
