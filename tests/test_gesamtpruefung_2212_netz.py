# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 22.12.2026 - Bereich Netz (Konsole, fremde Antworten, config.ini).

Zu jedem Befund gehoert eine Gegenprobe: ohne die Korrektur schlaegt der Test an. Alles laeuft gegen Attrappen auf
127.0.0.1 oder ganz ohne Netz; kein Fenster, kein Einstellungsordner.

Aufrufe an die Konsole (``payload_versand``, ``shadowmount_api``)
* N1  Der Payload Manager und die ShadowMount+-Schnittstelle werden nie ueber den Proxy des Systems gefragt
* N2  ``pldmgr_ablageort``: gueltiges JSON, das kein Objekt ist, endet nicht mit AttributeError

Dienste der Konsole (``konsole_dienste``)
* N3  Eine Adresse mit leerem oder ueberlangem Namensteil heisst "nicht erreichbar" (UnicodeError aus dem IDNA-Kodieren)

Fremde Antworten (``werkzeug_updates``, ``ampr_updates``)
* N4  ``assets``/``anhaenge`` als Zahl oder Wahrheitswert und tief geschachteltes JSON werfen nicht

App-Datenbank der Konsole (``ps5_appdb``)
* N5  Eine leere oder nicht lesbare app.db wird nicht bis zum Programmende gemerkt

config.ini / profiles.ini von ShadowMount+ (``shadowmount_config``)
* N6  ``fakelib_mode`` und ``fakelib_exclude`` sind ein Schluessel: Ersetzen loescht den Eintrag nicht, der letzte gilt
* N7  Derselbe Abschnitt zweimal in der Datei: geschrieben wird in allen, nicht nur im ersten
* N8  Eine wiederholte Zeile, die ihren Wert behaelt, bleibt Byte fuer Byte stehen

Fassungsvergleich (``werkzeugstaende``)
* N9  Angehaengte Nullen sind keine andere Fassung (1.0 = 1.0.0)
"""
from __future__ import annotations

import http.server
import json
import os
import sqlite3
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

from ps5_validator.utils import ampr_updates as au            # noqa: E402
from ps5_validator.utils import konsole_dienste as kd         # noqa: E402
from ps5_validator.utils import payload_versand as pv         # noqa: E402
from ps5_validator.utils import ps5_appdb as adb              # noqa: E402
from ps5_validator.utils import shadowmount_api as sma        # noqa: E402
from ps5_validator.utils import shadowmount_config as sc      # noqa: E402
from ps5_validator.utils import werkzeug_updates as wu        # noqa: E402
from ps5_validator.utils import werkzeugstaende as ws         # noqa: E402

_PROXY_NAMEN = ("http_proxy", "https_proxy", "all_proxy", "no_proxy")


def _dienst(name: str, antwort, gesehen: list) -> http.server.ThreadingHTTPServer:
    """Ein kleiner HTTP-Dienst auf 127.0.0.1. ``"PROXY"`` beantwortet alles mit 503, wie ein Proxy, der das Ziel nicht kennt."""
    class Bearbeiter(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:     # noqa: ANN002 - kein Protokoll auf der Konsole
            pass

        def _tun(self) -> None:
            laenge = int(self.headers.get("Content-Length") or 0)
            if laenge:
                self.rfile.read(laenge)
            gesehen.append((name, self.command, self.path))
            koerper = antwort(self.path) if callable(antwort) else antwort
            self.send_response(503 if name == "PROXY" else 200)
            self.send_header("Content-Length", str(len(koerper)))
            self.end_headers()
            self.wfile.write(koerper)

        do_GET = do_POST = _tun

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Bearbeiter)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


# ====================================================================================================================
# N1  Aufrufe an die Konsole nie ueber den Proxy
# ====================================================================================================================
class KonsoleOhneProxyTests(unittest.TestCase):
    """``urllib.request.urlopen`` nimmt den Proxy des Systems - der kennt die Konsole im Heimnetz nicht.

    Gemessen: Mit eingestelltem Proxy kam jede Anfrage an den Payload Manager (Port 8084) und an die Schnittstelle von
    ShadowMount+ (Port 10101) beim Proxy an, keine bei der Konsole. Aufrufe ins Internet gehen weiter ueber den Proxy.
    """

    def setUp(self) -> None:
        self.gesehen: list = []
        self.konsole = _dienst("konsole", self._antwort, self.gesehen)
        self.proxy = _dienst("PROXY", b"<html>Proxy: Ziel nicht erreichbar</html>", self.gesehen)
        for server in (self.konsole, self.proxy):
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
        self.port = self.konsole.server_address[1]
        # Der Proxy steht in der Umgebung; ``urlopen`` baut seinen Sammel-Oeffner beim ersten Aufruf und behaelt ihn.
        umgebung = mock.patch.dict(os.environ)
        umgebung.start()
        self.addCleanup(umgebung.stop)
        for name in list(os.environ):
            if name.lower() in _PROXY_NAMEN:
                del os.environ[name]
        os.environ["http_proxy"] = "http://127.0.0.1:%d" % self.proxy.server_address[1]
        self.addCleanup(setattr, urllib.request, "_opener", urllib.request._opener)
        urllib.request._opener = None

    @staticmethod
    def _antwort(pfad: str) -> bytes:
        if pfad.startswith("/api/"):
            return b'{"status": 0, "shadowmount_version": "1.7"}'
        return b'{"folder_name": "kstuff"}'

    def _wer(self) -> list:
        return sorted({wer for wer, _methode, _pfad in self.gesehen})

    def test_der_payload_manager_wird_direkt_gefragt(self) -> None:
        try:
            ort = pv.pldmgr_ablageort("127.0.0.1", "kstuff.elf", port=self.port)
        except OSError as fehler:                     # ohne die Korrektur: HTTP 503 vom Proxy
            ort = fehler
        self.assertEqual(["konsole"], self._wer(), "die Anfrage ging an den Proxy: %r" % (ort,))
        self.assertEqual("/data/pldmgr/payloads/kstuff/kstuff.elf", ort)
        # Ablegen und Starten ebenso (zwei POST)
        self.gesehen.clear()
        pv.ueber_pldmgr("127.0.0.1", b"\x7fELF" + b"\0" * 996, "kstuff.elf", port=self.port)
        self.assertEqual(["konsole"], self._wer())
        self.assertIn("POST", {methode for _wer, methode, _pfad in self.gesehen})
        # Gegenrichtung: Ein Aufruf ins Internet (hier dieselbe Attrappe als "fremde Adresse") geht weiter ueber den Proxy.
        self.gesehen.clear()
        with self.assertRaises(OSError):
            ws.spiegel_holen("http://127.0.0.1:%d/payloads.json" % self.port, 5.0)
        self.assertEqual(["PROXY"], self._wer())

    def test_die_shadowmount_schnittstelle_wird_direkt_gefragt(self) -> None:
        self.assertEqual((True, "1.7"), sma.erreichbar(host="127.0.0.1", port=self.port))
        self.assertEqual(["konsole"], self._wer())


# ====================================================================================================================
# N2  pldmgr_ablageort: JSON, aber kein Objekt
# ====================================================================================================================
class AblageortAntwortTests(unittest.TestCase):
    def test_json_das_kein_objekt_ist_gilt_wie_eine_unlesbare_antwort(self) -> None:
        with mock.patch.object(pv, "_pldmgr_ruf", return_value="kein json"):
            erwartet = pv.pldmgr_ablageort("192.0.2.1", "kstuff.elf")
        self.assertTrue(erwartet.endswith("/kstuff.elf"), erwartet)
        with mock.patch.object(pv, "_pldmgr_ruf", return_value="[]"):
            self.assertEqual(erwartet, pv.pldmgr_ablageort("192.0.2.1", "kstuff.elf"))
        for antwort in ("null", "42", '"text"', "[1, 2]", "true", "[" * 100000):
            with self.subTest(antwort=antwort[:12]), mock.patch.object(pv, "_pldmgr_ruf", return_value=antwort):
                self.assertEqual(erwartet, pv.pldmgr_ablageort("192.0.2.1", "kstuff.elf"))
        with mock.patch.object(pv, "_pldmgr_ruf", return_value='{"folder_name": "anders"}'):
            self.assertIn("/anders/", pv.pldmgr_ablageort("192.0.2.1", "kstuff.elf"), "ein Objekt gilt weiter")


# ====================================================================================================================
# N3  Adresse, die schon am IDNA-Kodieren scheitert
# ====================================================================================================================
class AdresseOhneGueltigenNamenTests(unittest.TestCase):
    """``ps5..fritz.box``, ``.ps5`` oder ein Namensteil ueber 63 Zeichen: ``socket.create_connection`` wirft UnicodeError,
    bevor ein Name aufgeloest wird (es geht nichts ins Netz). Das ist "nicht erreichbar", kein Absturz."""

    NAMEN = ("ps5..fritz.box", ".ps5", "a" * 64 + ".local")

    def test_jede_einzelprobe_meldet_nicht_erreichbar(self) -> None:
        elfldr, ftpsrv, cleanup = kd.dienst("elfldr9021"), kd.dienst("ftpsrv"), kd.dienst("ps5cleanup")
        for eintrag in (elfldr, ftpsrv, cleanup):
            self.assertIsNotNone(eintrag)
        for name in self.NAMEN:
            with self.subTest(name=name[:20]):
                self.assertFalse(kd.port_offen(name, 9, 0.5))
                self.assertEqual((False, False), kd.dienst_pruefen(name, elfldr, 0.5))
                self.assertEqual("", kd.laufende_version(name, ftpsrv, 0.5))
                self.assertFalse(kd.port_gehoert_fremdem(name, cleanup, 0.5))
        self.assertFalse(kd.warten_bis_bereit("ps5..fritz.box", elfldr, 0.6))

    def test_die_uebersicht_verliert_keinen_faden(self) -> None:
        gestorben: list = []
        haken = threading.excepthook
        threading.excepthook = lambda angaben: gestorben.append(type(angaben.exc_value).__name__)
        try:
            uebersicht = kd.pruefen("ps5..fritz.box", zeit=0.5)
        finally:
            threading.excepthook = haken
        self.assertEqual([], gestorben, "%d Prueffaeden endeten mit einer Ausnahme" % len(gestorben))
        self.assertEqual(0, uebersicht.anzahl_laufend)


# ====================================================================================================================
# N4  Fremde Antworten in falscher Form
# ====================================================================================================================
class FremdeAntwortInFalscherFormTests(unittest.TestCase):
    TIEF = "[" * 100000

    @staticmethod
    def _freigaben(anhaenge) -> str:
        return json.dumps([{"tag_name": "v9.9.9", "assets": anhaenge}])

    def test_freigaben_lesen_ohne_liste_bei_den_anhaengen(self) -> None:
        for anhaenge in (5, True):
            with self.subTest(assets=anhaenge):
                freigaben = wu.freigaben_lesen(self._freigaben(anhaenge))
                self.assertEqual(["v9.9.9"], [f.tag for f in freigaben], "die Freigabe bleibt")
                self.assertEqual((), tuple(freigaben[0].anhaenge))
        # dieselbe Form im eigenen Zwischenspeicher
        freigaben = wu.freigaben_lesen([{"tag": "v9.9.9", "anhaenge": 5}])
        self.assertEqual([("v9.9.9", ())], [(f.tag, tuple(f.anhaenge)) for f in freigaben])
        # wie bisher: Text und Objekt an dieser Stelle, und eine richtige Liste
        for anhaenge in ("x", {"a": 1}):
            self.assertEqual((), tuple(wu.freigaben_lesen(self._freigaben(anhaenge))[0].anhaenge))
        gut = wu.freigaben_lesen(self._freigaben([{"name": "a.elf", "size": 3, "browser_download_url": "https://github.com/x/a.elf"}]))
        self.assertEqual(["a.elf"], [a.name for a in gut[0].anhaenge])

    def test_tief_geschachteltes_json_ist_nicht_lesbar(self) -> None:
        self.assertFalse(wu._ist_liste(self.TIEF))
        self.assertEqual([], wu.freigaben_lesen(self.TIEF))
        self.assertEqual([], au.angebote_lesen(self.TIEF))
        self.assertEqual([], au.ng_angebote_lesen(self.TIEF))

    def test_ampr_angebote_ohne_liste_bei_den_anhaengen(self) -> None:
        for anhaenge in (5, True):
            self.assertEqual([], au.angebote_lesen(self._freigaben(anhaenge)), anhaenge)
            self.assertEqual([], au.ng_angebote_lesen(self._freigaben(anhaenge)), anhaenge)

    def test_pruefen_urteilt_statt_zu_werfen(self) -> None:
        werkzeuge = [w for w in wu.WERKZEUGE if w.quelle and wu.quelle_zerlegen(w.quelle)[0] == "github"][:3]
        self.assertEqual(3, len(werkzeuge))

        class Netz:
            def __init__(self, text: str) -> None:
                self.text = text

            def abfragen(self, quelle: str, etag: str = "", anzahl: int = 0):    # noqa: ANN201, ARG002
                return wu.Antwort(200, self.text, "")

        def lauf(text: str, speicher: "dict | None" = None) -> set:
            befunde, _neuer = wu.pruefen(werkzeuge, wu.Bestand(), Netz(text), speicher=speicher, jetzt=time.time())
            self.assertEqual(len(werkzeuge), len(befunde))
            return {(b.status, b.meldung) for b in befunde}

        self.assertEqual({(wu.STATUS_UNKLAR, wu.MELDUNG_KEINE_DATEI)}, lauf(self._freigaben(5)))
        self.assertEqual({(wu.STATUS_UNKLAR, wu.MELDUNG_KEINE_DATEI)}, lauf(self._freigaben(True)))
        self.assertEqual({(wu.STATUS_FEHLER, wu.MELDUNG_ANTWORT)}, lauf(self.TIEF))
        # Der Zwischenspeicher mit ``anhaenge`` als Zahl - frisch (wird nicht gefragt) und alt (Antwort unlesbar)
        quelle = werkzeuge[0].quelle
        for zeit, text in ((int(time.time()), "[]"), (1, "<html>")):
            with self.subTest(zeit=zeit):
                speicher = {quelle: {"etag": "", "stand": "2026-12-22", "zeit": zeit,
                                     "freigaben": [{"tag": "v9.9.9", "anhaenge": 5}]}}
                self.assertNotIn(wu.STATUS_NEU, {status for status, _meldung in lauf(text, speicher)})


# ====================================================================================================================
# N5  app.db: nur merken, was gelesen wurde
# ====================================================================================================================
class AppDbMerkenTests(unittest.TestCase):
    URI = "https://sgst.prod.dl.playstation.net/sgst/prod/00/np/PPSA01234_00/abc-version.xml"

    def setUp(self) -> None:
        gemerkt = dict(adb._CACHE)
        adb._CACHE.clear()
        self.addCleanup(adb._CACHE.update, gemerkt)
        self.addCleanup(adb._CACHE.clear)

    def _db(self, zeilen: list) -> bytes:
        with tempfile.TemporaryDirectory() as tmp:
            pfad = os.path.join(tmp, "app.db")
            con = sqlite3.connect(pfad)
            con.execute("CREATE TABLE tbl_appbrowse (TITLE_ID TEXT, VERSION_FILE_URI TEXT)")
            for zeile in zeilen:
                con.execute("INSERT INTO tbl_appbrowse VALUES (?, ?)", zeile)
            con.commit()
            con.close()
            with open(pfad, "rb") as fh:
                return fh.read()

    def test_nach_einer_unlesbaren_oder_leeren_app_db_wird_wieder_gefragt(self) -> None:
        gut = self._db([("PPSA01234", self.URI)])
        faelle = {"halbe Datei": gut[:len(gut) // 2], "kein SQLite": b"kein sqlite" * 50, "0 Bytes": b"",
                  "Tabelle ohne Zeilen": self._db([])}
        for titel, kaputt in faelle.items():
            adb._CACHE.clear()
            with mock.patch.object(adb, "_app_db_laden", side_effect=[kaputt, gut, gut]) as laden:
                self.assertEqual("", adb.version_uri_lesen("PPSA01234", "192.0.2.1", 2121, 5.0), titel)
                self.assertEqual({}, dict(adb._CACHE), "%s: ein Fehlversuch wird nicht gemerkt" % titel)
                self.assertEqual(self.URI, adb.version_uri_lesen("PPSA01234", "192.0.2.1", 2121, 5.0), titel)
                self.assertEqual(2, laden.call_count, titel)
                # wie bisher: Was gut gelesen wurde, gilt fuer die Sitzung - auch fuer einen Titel, der nicht darin steht.
                self.assertEqual("", adb.version_uri_lesen("PPSA09999", "192.0.2.1", 2121, 5.0), titel)
                self.assertEqual(self.URI, adb.version_uri_lesen("ppsa01234", "192.0.2.1", 2121, 5.0), titel)
                self.assertEqual(2, laden.call_count, titel)

    def test_der_leser_nennt_dem_aufrufer_den_fehler(self) -> None:
        gut = self._db([("PPSA01234", self.URI)])
        fehler: list = []
        self.assertEqual({"PPSA01234": self.URI}, adb._app_db_auslesen(gut, fehler))
        self.assertEqual([], fehler)
        self.assertEqual({}, adb._app_db_auslesen(b"kein sqlite" * 50, fehler))
        self.assertEqual(1, len(fehler))
        self.assertIsInstance(fehler[0], sqlite3.Error)
        self.assertEqual({}, adb._app_db_auslesen(b"kein sqlite" * 50), "ohne Liste wie bisher")


# ====================================================================================================================
# N6-N8  config.ini / profiles.ini im Format 2
# ====================================================================================================================
class AppDbOhneAdressenTests(unittest.TestCase):
    """Gegenlesen 22.12.2026: Eine heile app.db ohne eine einzige Adresse ist ein Ergebnis - sie wird gemerkt, nicht je Titel neu geholt."""

    @staticmethod
    def _db(zeilen: "list[tuple[str, str | None]]") -> bytes:
        import sqlite3
        import tempfile
        with tempfile.TemporaryDirectory() as ordner:
            pfad = os.path.join(ordner, "app.db")
            con = sqlite3.connect(pfad)
            con.execute("CREATE TABLE tbl_appbrowse (TITLE_ID TEXT, VERSION_FILE_URI TEXT)")
            con.executemany("INSERT INTO tbl_appbrowse VALUES (?, ?)", zeilen)
            con.commit()
            con.close()
            with open(pfad, "rb") as fh:
                return fh.read()

    def test_ohne_adressen_wird_gemerkt_ohne_zeilen_nicht(self) -> None:
        for zeilen, abrufe in (([("PPSA00001", None)], 1), ([], 2)):
            with self.subTest(zeilen=zeilen), mock.patch.dict(adb._CACHE, {}, clear=True), \
                    mock.patch.object(adb, "_app_db_laden", return_value=self._db(zeilen)) as laden:
                for _ in range(2):
                    self.assertEqual("", adb.version_uri_lesen("PPSA00001", "192.0.2.1", 2121, 5.0))
                self.assertEqual(abrufe, laden.call_count)


class FakelibEinSchluesselTests(unittest.TestCase):
    """``fakelib_mode=<ID>:<Modus>`` und ``fakelib_exclude=<ID>`` der Ansicht sind beide ``[game:ID] fakelib``."""

    def test_die_title_id_zaehlt_ohne_beachtung_der_schreibung(self) -> None:
        """Eine Zeile in anderer Schreibung vor dem unveraenderten Eintrag desselben Titels: Der letzte gilt."""
        alt = self._profil("full")
        eintrag = "fakelib_mode=PPSA01234:full"
        for neu, erwartet in (("fakelib_exclude=ppsa01234\n" + eintrag, "full"), (eintrag + "\nfakelib_exclude=ppsa01234", "disabled")):
            ansicht = sc.ansicht(self.LEER, alt)
            self.assertIn(eintrag, ansicht)
            _c, profil, _u = sc.zurueckschreiben(ansicht.replace(eintrag, neu), self.LEER, alt)
            self.assertEqual(["fakelib = " + erwartet], [z for z in profil.splitlines() if z.startswith("fakelib")], profil)

    LEER = "[config]\nversion = 2\n"

    def _profil(self, modus: str) -> str:
        return "[config]\nversion = 2\n\n[game:PPSA01234]\nfakelib = %s\n" % modus

    def _spiele(self, profile: str) -> list:
        return [z for z in sc.ansicht("", profile).splitlines() if z.startswith("fakelib")]

    def test_ersetzen_durch_den_alten_namen_loescht_den_eintrag_nicht(self) -> None:
        for modus in ("disabled", "full", "emulators"):
            profil = self._profil(modus)
            ansicht = sc.ansicht(self.LEER, profil)
            self.assertIn("fakelib_mode=PPSA01234:%s" % modus, ansicht.splitlines())
            neu = ansicht.replace("fakelib_mode=PPSA01234:%s" % modus, "fakelib_exclude=PPSA01234")
            _config, geschrieben, uebergangen = sc.zurueckschreiben(neu, self.LEER, profil)
            self.assertEqual([], uebergangen, modus)
            self.assertEqual(["fakelib_mode=PPSA01234:disabled"], self._spiele(geschrieben), modus)
            self.assertIn("fakelib = disabled", geschrieben.splitlines(), modus)
            self.assertNotIn("# fakelib = disabled", geschrieben, modus)
            if modus == "disabled":
                self.assertEqual(profil, geschrieben, "derselbe Modus unter anderem Namen aendert die Datei nicht")

    def test_der_letzte_eintrag_eines_titels_gilt(self) -> None:
        kopf = sc.ANSICHT_MARKE + "\n"
        _c, profil, _u = sc.zurueckschreiben(kopf + "fakelib_mode=PPSA01234:full\nfakelib_exclude=PPSA01234\n", self.LEER, self.LEER)
        self.assertEqual(["fakelib_mode=PPSA01234:disabled"], self._spiele(profil))
        _c, profil, _u = sc.zurueckschreiben(kopf + "fakelib_exclude=PPSA01234\nfakelib_mode=PPSA01234:full\n", self.LEER, self.LEER)
        self.assertEqual(["fakelib_mode=PPSA01234:full"], self._spiele(profil))
        # Dasselbe neben einer Zeile, die schon in der Datei steht: dahinter gestellt gilt der alte Name, davor gestellt bleibt
        # der Modus der Datei (bis dahin schrieb auch die davor gestellte Zeile "disabled" - der letzte Eintrag galt nicht).
        voll = self._profil("full")
        ansicht = sc.ansicht(self.LEER, voll)
        dahinter = ansicht.replace("fakelib_mode=PPSA01234:full", "fakelib_mode=PPSA01234:full\nfakelib_exclude=PPSA01234")
        davor = ansicht.replace("fakelib_mode=PPSA01234:full", "fakelib_exclude=PPSA01234\nfakelib_mode=PPSA01234:full")
        _c, profil, _u = sc.zurueckschreiben(dahinter, self.LEER, voll)
        self.assertEqual(["fakelib_mode=PPSA01234:disabled"], self._spiele(profil))
        _c, profil, _u = sc.zurueckschreiben(davor, self.LEER, voll)
        self.assertEqual(voll, profil)
        # wie bisher: ganz entfernt heisst auskommentiert, ein anderer Titel bleibt unberuehrt
        zwei = self._profil("full") + "\n[game:PPSA05678]\nfakelib = emulators\n"
        weg = sc.ansicht(self.LEER, zwei).replace("fakelib_mode=PPSA01234:full\n", "")
        _c, profil, _u = sc.zurueckschreiben(weg, self.LEER, zwei)
        self.assertEqual(["fakelib_mode=PPSA05678:emulators"], self._spiele(profil))
        self.assertIn("# fakelib = full", profil.splitlines())


class DoppelterAbschnittTests(unittest.TestCase):
    """Steht ``[scan]`` zweimal in der Datei, zeigt die Ansicht die Schluessel beider Abschnitte - also muss das Schreiben
    auch beide erreichen. Bis dahin wurde nur der erste bearbeitet."""

    CONFIG = "[config]\nversion = 2\n\n[scan]\npath = /a\n\n[mount]\nmode = rw\n\n[scan]\npath = /b\n"

    def _pfade(self, config: str) -> list:
        return [z for z in sc.ansicht(config).splitlines() if z.startswith("scanpath=")]

    def test_entfernen_und_aendern_erreicht_den_zweiten_abschnitt(self) -> None:
        ansicht = sc.ansicht(self.CONFIG)
        self.assertEqual(["scanpath=/a", "scanpath=/b"], self._pfade(self.CONFIG))
        faelle = {"/b entfernt": ansicht.replace("scanpath=/b\n", ""),
                  "/a entfernt": ansicht.replace("scanpath=/a\n", ""),
                  "/b wird /c": ansicht.replace("scanpath=/b", "scanpath=/c"),
                  "beide entfernt": ansicht.replace("scanpath=/a\n", "").replace("scanpath=/b\n", ""),
                  "/c dazu": ansicht + "scanpath=/c\n"}
        for titel, neu in faelle.items():
            with self.subTest(titel):
                config, _profile, uebergangen = sc.zurueckschreiben(neu, self.CONFIG)
                self.assertEqual([], uebergangen)
                self.assertEqual([z for z in neu.splitlines() if z.startswith("scanpath=")], self._pfade(config))
                self.assertEqual(2, config.count("[scan]"), "es kommt kein dritter Abschnitt dazu")
                self.assertIn("mode = rw", config.splitlines())
        config, _profile, _u = sc.zurueckschreiben(faelle["/b wird /c"], self.CONFIG)
        self.assertEqual(self.CONFIG.replace("path = /b", "path = /c"), config, "nur die eine Zeile aendert sich")


class UnberuehrteZeileTests(unittest.TestCase):
    CONFIG = ('[config]\nversion = 2\n\n[scan]\npath = /mnt/usb0/games\npath = "/data/My Games"  # zweiter\n'
              "path   =   /mnt/ext0  ; dritter\n\n[mount]\nmode = ro\n")

    def test_wer_einen_pfad_aendert_laesst_die_anderen_zeilen_bytegleich(self) -> None:
        ansicht = sc.ansicht(self.CONFIG)
        neu = ansicht.replace("scanpath=/mnt/usb0/games", "scanpath=/mnt/usb1/games")
        config, _profile, _u = sc.zurueckschreiben(neu, self.CONFIG)
        self.assertEqual(self.CONFIG.replace("path = /mnt/usb0/games", "path = /mnt/usb1/games"), config)
        # mit CRLF genauso
        crlf = self.CONFIG.replace("\n", "\r\n")
        config, _profile, _u = sc.zurueckschreiben(neu, crlf)
        self.assertEqual(crlf.replace("path = /mnt/usb0/games", "path = /mnt/usb1/games"), config)
        # wie bisher: Wer den Wert aendert, bekommt die Zeile neu geschrieben, und ein vierter Pfad kommt dahinter.
        config, _profile, _u = sc.zurueckschreiben(ansicht.replace("scanpath=/mnt/ext0", "scanpath=/mnt/ext1") + "scanpath=/x\n",
                                                   self.CONFIG)
        zeilen = config.splitlines()
        self.assertIn("path = /mnt/ext1", zeilen)
        self.assertEqual(zeilen.index("path = /mnt/ext1") + 1, zeilen.index("path = /x"))
        self.assertIn('path = "/data/My Games"  # zweiter', zeilen)


# ====================================================================================================================
# N9  Fassungsvergleich
# ====================================================================================================================
class AngehaengteNullenTests(unittest.TestCase):
    def test_angehaengte_nullen_sind_dieselbe_fassung(self) -> None:
        for kurz, lang in (("1.0", "1.0.0"), ("0.6", "0.6.0"), ("2.14", "2.14.0"), ("1.8", "1.8.0.0"), ("13", "13.0"),
                           ("1.7beta5", "1.7beta5.0")):
            self.assertEqual("gleich", ws.vergleiche(kurz, lang), (kurz, lang))
            self.assertEqual("gleich", ws.vergleiche(lang, kurz), (lang, kurz))
        # wie bisher: Erst was nach den Nullen kommt, entscheidet.
        for unsere, ihre, erwartet in (("1.0", "1.0.0.1", "aelter"), ("1.0.0.1", "1.0", "neuer"), ("1.0", "1.0.1", "aelter"),
                                       ("0.21", "0.21.1", "aelter"), ("1.2", "1.10", "aelter"), ("1.10", "1.9", "neuer"),
                                       ("1.0.0-beta3", "1.0.0", "aelter"), ("1.0.0", "1.0.0-beta3", "neuer"),
                                       ("1.7alpha13", "1.7beta2", "unklar"), ("", "1.0", "unklar")):
            with self.subTest(unsere=unsere, ihre=ihre):
                self.assertEqual(erwartet, ws.vergleiche(unsere, ihre))

    def test_eine_vorabfassung_hinter_nullen_bleibt_vorabfassung(self) -> None:
        """1.0 gegen 1.0.0-beta3 muss dasselbe sagen wie 1.0.0 gegen 1.0.0-beta3 (dort schon bisher: "neuer")."""
        self.assertEqual(ws.vergleiche("1.0.0", "1.0.0-beta3"), ws.vergleiche("1.0", "1.0.0-beta3"))
        self.assertEqual("neuer", ws.vergleiche("1.0", "1.0.0-beta3"))
        self.assertEqual("aelter", ws.vergleiche("1.0.0-beta3", "1.0"))

    def test_kein_rueckstand_wo_keiner_ist(self) -> None:
        def liste(fassung: str) -> list:
            return [{"name": "tool", "filename": "tool_v%s.elf" % fassung, "version": "v" + fassung, "source": "x"}]
        self.assertEqual([], ws.rueckstaende({"tool_v1.0.elf": "1.0"}, liste("1.0.0")))
        self.assertEqual([("tool_v1.0.elf", "1.0", "1.0.1", "x")], ws.rueckstaende({"tool_v1.0.elf": "1.0"}, liste("1.0.1")))


if __name__ == "__main__":
    unittest.main()
