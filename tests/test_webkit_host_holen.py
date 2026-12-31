# -*- coding: utf-8 -*-
"""Der Host des WebKit Autoloaders wird nicht mehr mitgeliefert, sondern beim Klick geladen (seit v1.9.90).

Dieser Teil: ``werkzeug_updates.webkit_host_holen`` - rein gegen eine Nachbildung des Netzes. Die Seite (Fortschritt,
Start, Fehlermeldungen) prueft test_webkit_seite.HostLadenTests; die Bauplaene und der Ordner KlassenTests unten.

Ins Netz geht kein Test.
"""
from __future__ import annotations

import errno
import json
import os
import ssl
import sys
import tempfile
import threading
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("webkit_host_holen")

from ps5_validator.utils import konsole_ftp                  # noqa: E402
from ps5_validator.utils import werkzeug_updates as wu      # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402
from webkit_host_attrappen import (BASIS_ADRESSE, FREIGABEN, FakeNetz,  # noqa: E402
                                   freigabe as _freigabe, inhalt as _inhalt)

class HostHolenTests(unittest.TestCase):

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.basis = self._tmp.name

    def _ordner(self) -> Path:
        return Path(wu.update_ordner(self.basis)) / wu.ORT_WEBKIT

    def _holen(self, art, fassung, netz, **kw):
        return wu.webkit_host_holen(art, fassung, self.basis, netz, **kw)

    def test_der_host_kommt_geprueft_an_seinen_platz(self) -> None:
        for art, name in (("exe", "webkit-autoloader-host_v0.6.2.exe"), ("py", "webkit-autoloader-host_v0.6.2.py")):
            with self.subTest(art=art):
                netz = FakeNetz(FREIGABEN)
                ergebnis = self._holen(art, "0.6.2", netz)
                self.assertEqual("", ergebnis.fehler, ergebnis)
                self.assertEqual(str(self._ordner() / name), ergebnis.pfad)
                self.assertEqual(_inhalt(name), Path(ergebnis.pfad).read_bytes())
                self.assertEqual([BASIS_ADRESSE + "v0.6.2/" + name], netz.geladen, "nur diese eine Datei")

    def test_eine_alte_fassung_weit_hinten_wird_gefunden(self) -> None:
        """Gesamtpruefung 27.11.2026: Gesucht wurde nur unter den 12 neuesten Freigaben - 0.4.0 steht laengst dahinter, und es hiess
        "keine Freigabe". Jetzt fragt das Nachschlagen 100 Freigaben ab."""
        viele = [_freigabe("v0.9.%d" % n) for n in range(15, 0, -1)] + [_freigabe("v0.4.0")]
        netz = FakeNetz(viele)
        ergebnis = self._holen("exe", "0.4.0", netz)
        self.assertEqual("", ergebnis.fehler, ergebnis)
        self.assertEqual(wu.WEBKIT_HOST_FREIGABEN, netz.anzahl)
        self.assertTrue(ergebnis.pfad.endswith("host_v0.4.0.exe"), ergebnis)

    def test_es_gilt_die_gewaehlte_fassung_nicht_die_neueste(self) -> None:
        netz = FakeNetz(FREIGABEN)
        ergebnis = self._holen("exe", "0.6.1", netz)
        self.assertTrue(ergebnis.pfad.endswith("host_v0.6.1.exe"), ergebnis)
        self.assertEqual([BASIS_ADRESSE + "v0.6.1/webkit-autoloader-host_v0.6.1.exe"], netz.geladen)

    def test_eine_vorabmarke_zaehlt_nicht_als_die_fassung(self) -> None:
        """``v0.6.0-pre-4488577`` ist nicht ``v0.6.0`` - die Fassung 0.6.0 ist die fertige."""
        netz = FakeNetz([_freigabe("v0.6.0-pre-4488577")])
        ergebnis = self._holen("exe", "0.6.0", netz)
        self.assertEqual(wu.HOST_KEINE_FREIGABE, ergebnis.fehler)
        self.assertEqual([], netz.geladen)

    def test_ohne_netz_bleibt_nichts_liegen_und_es_wird_gemeldet(self) -> None:
        ergebnis = self._holen("exe", "0.6.2", FakeNetz(FREIGABEN, ausfall=OSError("getaddrinfo failed")))
        self.assertEqual(wu.HOST_NETZ, ergebnis.fehler)
        self.assertIn("getaddrinfo", ergebnis.detail)
        self.assertEqual("", ergebnis.pfad)
        self.assertFalse(self._ordner().exists())

    def test_anfragegrenze_und_serverfehler_haben_je_ihren_grund(self) -> None:
        self.assertEqual(wu.HOST_LIMIT, self._holen("exe", "0.6.2", FakeNetz(FREIGABEN, status=429)).fehler)
        self.assertEqual(wu.HOST_NETZ, self._holen("exe", "0.6.2", FakeNetz(FREIGABEN, status=503)).fehler)

    def test_eine_unbekannte_fassung_wird_nicht_durch_eine_andere_ersetzt(self) -> None:
        netz = FakeNetz(FREIGABEN)
        ergebnis = self._holen("exe", "9.9.9", netz)
        self.assertEqual((wu.HOST_KEINE_FREIGABE, "v9.9.9"), (ergebnis.fehler, ergebnis.detail))
        self.assertEqual([], netz.geladen)

    def test_fehlt_der_anhang_wird_nichts_geladen(self) -> None:
        netz = FakeNetz([_freigabe("v0.6.2", ohne=("webkit-autoloader-host_v0.6.2.py",))])
        self.assertEqual(wu.HOST_KEINE_DATEI, self._holen("py", "0.6.2", netz).fehler)
        self.assertEqual([], netz.geladen)
        self.assertEqual("", self._holen("exe", "0.6.2", netz).fehler, "die andere Art desselben Release geht")

    def test_ohne_pruefsumme_in_der_freigabe_wird_nichts_geladen(self) -> None:
        """Ein Programm, das gleich gestartet wird, nimmt man nicht ungeprueft."""
        netz = FakeNetz([_freigabe("v0.6.2", ohne_summe=True)])
        ergebnis = self._holen("exe", "0.6.2", netz)
        self.assertEqual(wu.HOST_OHNE_SUMME, ergebnis.fehler)
        self.assertEqual([], netz.geladen)
        self.assertFalse(self._ordner().exists())

    def test_eine_verfaelschte_datei_wird_verworfen(self) -> None:
        netz = FakeNetz(FREIGABEN)
        netz.verfaelscht = True
        ergebnis = self._holen("exe", "0.6.2", netz)
        self.assertEqual(wu.HOST_PRUEFSUMME, ergebnis.fehler)
        self.assertEqual("", ergebnis.pfad)
        uebrig = list(self._ordner().glob("*")) if self._ordner().exists() else []
        self.assertEqual([], uebrig, "weder Datei noch Teildatei darf bleiben")
        zwischen = [p.name for p in Path(wu.update_ordner(self.basis)).glob(".*.teil")]
        self.assertEqual([], zwischen)

    def test_eine_adresse_ausserhalb_von_github_wird_nie_geladen(self) -> None:
        netz = FakeNetz([_freigabe("v0.6.2", adresse="https://evil.example/")])
        ergebnis = self._holen("exe", "0.6.2", netz)
        self.assertNotEqual("", ergebnis.fehler)
        self.assertEqual([], netz.geladen)

    def test_unbrauchbare_angaben_gehen_nicht_ins_netz(self) -> None:
        netz = FakeNetz(FREIGABEN)
        for art, fassung in (("elf", "0.6.2"), ("exe", "../0.6.2"), ("exe", ""), ("exe", "0.6.2/x")):
            with self.subTest(art=art, fassung=fassung):
                self.assertEqual(wu.HOST_SONST, self._holen(art, fassung, netz).fehler)
        self.assertEqual([], netz.geladen)

    def test_der_fortschritt_wird_gemeldet(self) -> None:
        meldungen: list = []
        self._holen("exe", "0.6.2", FakeNetz(FREIGABEN), melden=lambda was, **w: meldungen.append((was, w)))
        hole = [w for was, w in meldungen if was == "hole"]
        self.assertTrue(hole)
        self.assertEqual(hole[-1]["fertig"], hole[-1]["gesamt"])
        self.assertEqual("webkit-autoloader-host_v0.6.2.exe", hole[-1]["text"])

    def test_ein_gesetzter_abbruch_laedt_nichts(self) -> None:
        netz = FakeNetz(FREIGABEN)
        abbruch = threading.Event()
        abbruch.set()
        self.assertEqual(wu.HOST_ABGEBROCHEN, self._holen("exe", "0.6.2", netz, abbruch=abbruch).fehler)
        self.assertEqual([], netz.geladen)

    def test_jeder_grund_hat_einen_text_in_allen_sprachen(self) -> None:
        for code in wu.HOST_GRUENDE:
            for sprache in ("de", "en", "es", "it", "fr"):
                with self.subTest(code=code, sprache=sprache):
                    self.assertTrue(STRINGS["webkit.dl_grund_" + code][sprache])


class NeuesteHolenTests(unittest.TestCase):
    """``webkit_neueste_holen`` - die Seite zeigt immer die neueste Fassung von itsPLK (Nutzerwunsch 30.12.2026)."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.basis = self._tmp.name

    def _da(self) -> list[str]:
        wurzel = Path(wu.update_ordner(self.basis))
        return sorted(str(p.relative_to(wurzel)).replace(os.sep, "/") for p in wurzel.rglob("*") if p.is_file()
                      and p.name != wu.SPEICHER_DATEI)

    def test_der_installer_der_neuesten_kommt_geprueft_und_ohne_die_hosts(self) -> None:
        netz = FakeNetz([_freigabe("v0.9.1"), _freigabe("v0.9.0")])
        stand = wu.webkit_neueste_holen(self.basis, ["0.9.0", "0.8.4"], netz)
        name = "webkit-autoloader-installer_v0.9.1.elf"
        self.assertEqual(("0.9.1", "", ""), (stand.neueste, stand.fehler, stand.detail))
        self.assertEqual([BASIS_ADRESSE + "v0.9.1/" + name], netz.geladen, "nur der Installer")
        self.assertEqual(sorted(["%s/%s" % (wu.ORT_WEBKIT, name), "%s/%s" % (wu.ORT_PAYLOADS, name)]), self._da())
        self.assertEqual(_inhalt(name), Path(stand.pfad).read_bytes())

    def test_liegt_die_neueste_vor_wird_nichts_geladen(self) -> None:
        for vorhanden in (["0.9.1"], ["0.9.2", "0.9.0"]):
            with self.subTest(vorhanden=vorhanden):
                netz = FakeNetz([_freigabe("v0.9.1"), _freigabe("v0.9.0")])
                self.assertEqual(wu.WebkitStand("0.9.1"), wu.webkit_neueste_holen(self.basis, vorhanden, netz))
                self.assertEqual([], netz.geladen)

    def test_eine_vorabfassung_zaehlt_nicht_und_es_gilt_die_hoechste_nummer(self) -> None:
        """GitHub ordnet nicht nach der Fassung: Eine spaeter veroeffentlichte 0.8.5 steht vor der 0.10.0."""
        netz = FakeNetz([_freigabe("v0.11.0-pre-8736bec"), _freigabe("v0.8.5"), _freigabe("v0.10.0"), _freigabe("v0.9.1")])
        stand = wu.webkit_neueste_holen(self.basis, ["0.9.1"], netz)
        self.assertEqual("0.10.0", stand.neueste)
        self.assertTrue(stand.pfad.endswith("installer_v0.10.0.elf"), stand)

    def test_innerhalb_einer_stunde_fragt_es_nicht_noch_einmal(self) -> None:
        netz = FakeNetz([_freigabe("v0.9.1")])
        for _ in range(3):
            wu.webkit_neueste_holen(self.basis, ["0.9.1"], netz, jetzt=1000.0)
        self.assertEqual(1, netz.abgefragt)
        wu.webkit_neueste_holen(self.basis, ["0.9.1"], netz, jetzt=1000.0 + wu.FRISCH_SEKUNDEN)
        self.assertEqual(2, netz.abgefragt, "danach wieder")

    def test_der_zwischenspeicher_der_anderen_quellen_bleibt(self) -> None:
        fremd = {"etag": "x", "stand": "2026-12-30", "zeit": 5, "freigaben": []}
        self.assertTrue(wu.speicher_schreiben(self.basis, {"drakmor/ShadowMountPlus": fremd}))
        wu.webkit_neueste_holen(self.basis, ["0.9.1"], FakeNetz([_freigabe("v0.9.1")]))
        speicher = wu.speicher_lesen(self.basis)
        self.assertEqual(fremd, speicher["drakmor/ShadowMountPlus"])
        self.assertIn("itsPLK/ps5-webkit-autoloader", speicher)

    def test_an_der_anfragegrenze_antwortet_die_webseite(self) -> None:
        netz = FakeNetz([], status=429)
        netz.webseite_abfragen = lambda _q: wu.Antwort(200, json.dumps([_freigabe("v0.9.1")]))
        stand = wu.webkit_neueste_holen(self.basis, ["0.9.0"], netz)
        self.assertEqual(("0.9.1", ""), (stand.neueste, stand.fehler))
        self.assertTrue(stand.pfad)

        def _weg(_q):
            raise OSError("weg")

        netz.webseite_abfragen = _weg
        with tempfile.TemporaryDirectory() as basis:                  # ohne gespeicherte Antwort
            self.assertEqual(wu.HOST_LIMIT, wu.webkit_neueste_holen(basis, ["0.9.0"], netz).fehler)

    def test_auch_die_antwort_der_webseite_gilt_eine_stunde(self) -> None:
        """Gesamtpruefung 30.12.2026 (W6): An der Anfragegrenze fragte jedes Oeffnen der Seite Schnittstelle und Webseite neu."""
        netz, webseite = FakeNetz([], status=429), []

        def _seite(quelle):
            webseite.append(quelle)
            return wu.Antwort(200, json.dumps([_freigabe("v0.9.1")]))

        netz.webseite_abfragen = _seite
        for _ in range(3):
            self.assertEqual("0.9.1", wu.webkit_neueste_holen(self.basis, ["0.9.1"], netz, jetzt=1000.0).neueste)
        self.assertEqual((1, 1), (netz.abgefragt, len(webseite)))
        self.assertEqual("", wu.speicher_lesen(self.basis)["itsPLK/ps5-webkit-autoloader"]["etag"],
                         "ohne ETag: Danach kommt von der Schnittstelle wieder die ganze Liste")

    def test_unveraendert_seit_dem_letzten_mal(self) -> None:
        """Der Regelfall nach der ersten Stunde: 304 - es gilt die gespeicherte Liste, und sie zaehlt wieder als frisch."""
        netz = FakeNetz([_freigabe("v0.9.1")])
        wu.webkit_neueste_holen(self.basis, ["0.9.1"], netz, jetzt=1000.0)
        spaeter, etags = 1000.0 + wu.FRISCH_SEKUNDEN, []
        kennung = "itsPLK/ps5-webkit-autoloader"
        gemerkt = wu.speicher_lesen(self.basis)[kennung]
        gemerkt["etag"] = "abc"
        wu.speicher_schreiben(self.basis, {kennung: gemerkt})

        def _304(_quelle, etag="", **_kw):
            etags.append(etag)
            # Waehrend der Anfrage schreibt das Fenster "Updates" eine andere Quelle - sie muss bleiben.
            wu.speicher_schreiben(self.basis, {**wu.speicher_lesen(self.basis), "a/b": {"etag": "x", "freigaben": []}})
            return wu.Antwort(304, "", etag)

        netz.abfragen = _304
        netz.webseite_abfragen = lambda _q: self.fail("304 heisst: nichts Neues - die Webseite wird nicht gefragt")
        self.assertEqual(wu.WebkitStand("0.9.1"), wu.webkit_neueste_holen(self.basis, ["0.9.1"], netz, jetzt=spaeter))
        self.assertEqual(["abc"], etags)
        speicher = wu.speicher_lesen(self.basis)
        self.assertEqual((int(spaeter), "abc"), (speicher[kennung]["zeit"], speicher[kennung]["etag"]))
        self.assertIn("a/b", speicher)

    def test_das_vorabkennzeichen_der_freigabe_zaehlt_auch_ohne_zusatz_in_der_marke(self) -> None:
        vorab = {**_freigabe("v0.9.2"), "prerelease": True}
        stand = wu.webkit_neueste_holen(self.basis, ["0.9.1"], FakeNetz([vorab, _freigabe("v0.9.1")]))
        self.assertEqual(wu.WebkitStand("0.9.1"), stand)
        nur_vorab = wu.webkit_neueste_holen(tempfile.mkdtemp(dir=self.basis), ["0.9.1"], FakeNetz([vorab]))
        self.assertEqual((wu.HOST_KEINE_FREIGABE, "WebKit Autoloader"), (nur_vorab.fehler, nur_vorab.detail))

    def test_ein_anderer_status_ist_keine_anfragegrenze(self) -> None:
        netz = FakeNetz([], status=500)

        def _weg(_q):
            raise OSError("weg")

        netz.webseite_abfragen = _weg
        stand = wu.webkit_neueste_holen(self.basis, ["0.9.0"], netz)
        self.assertEqual((wu.HOST_NETZ, "HTTP 500"), (stand.fehler, stand.detail))

    def test_volle_platte_und_gesperrter_ordner_sind_kein_netzfehler(self) -> None:
        """Gesamtpruefung 30.12.2026 (W4): Beides hiess "Keine Verbindung zu GitHub ... Pruefen Sie die Internetverbindung"."""
        for fehler, grund in ((OSError(errno.ENOSPC, "No space left on device"), wu.HOST_ABLAGE),
                              (PermissionError(errno.EACCES, "Permission denied"), wu.HOST_ABLAGE),
                              (ConnectionResetError(errno.ECONNRESET, "reset"), wu.HOST_NETZ),
                              (TimeoutError("timed out"), wu.HOST_NETZ),
                              (ssl.SSLError(1, "record layer failure"), wu.HOST_NETZ),
                              (ssl.SSLSyscallError(5, "EOF"), wu.HOST_NETZ),
                              (urllib.error.URLError(OSError(errno.ENOENT, "x")), wu.HOST_NETZ)):
            for neueste in (True, False):
                with self.subTest(fehler=repr(fehler), neueste=neueste), tempfile.TemporaryDirectory() as basis, \
                        mock.patch.object(wu.shutil, "copyfile", side_effect=fehler):
                    netz = FakeNetz([_freigabe("v0.9.1")])
                    erg = (wu.webkit_neueste_holen(basis, ["0.9.0"], netz) if neueste
                           else wu.webkit_host_holen("exe", "0.9.1", basis, netz))
                    self.assertEqual(grund, erg.fehler)
                    self.assertNotIn("WebKit Autoloader:", erg.detail)

    def test_der_grund_ist_in_jeder_sprache_uebersetzbar(self) -> None:
        netz = FakeNetz([_freigabe("v0.9.1")])
        netz.verfaelscht = True
        stand = wu.webkit_neueste_holen(self.basis, ["0.9.0"], netz)
        text = konsole_ftp.meldung_text(stand.detail, lambda k, **w: STRINGS[k]["en"].format(**w))
        self.assertIn("SHA-256 does not match", text)

    def test_ohne_netz_bleibt_nichts_liegen_und_der_grund_kommt_zurueck(self) -> None:
        stand = wu.webkit_neueste_holen(self.basis, ["0.9.0"], FakeNetz([], ausfall=OSError("getaddrinfo failed")))
        self.assertEqual(("", "", wu.HOST_NETZ), (stand.neueste, stand.pfad, stand.fehler))
        self.assertEqual([], self._da())

    def test_eine_verfaelschte_oder_ungepruefte_datei_kommt_nie_an_ihren_platz(self) -> None:
        netz = FakeNetz([_freigabe("v0.9.1")])
        netz.verfaelscht = True
        stand = wu.webkit_neueste_holen(self.basis, ["0.9.0"], netz)
        self.assertEqual(("0.9.1", "", wu.HOST_PRUEFSUMME), (stand.neueste, stand.pfad, stand.fehler))
        self.assertEqual([], self._da())
        netz = FakeNetz([_freigabe("v0.9.1", ohne_summe=True)])
        with tempfile.TemporaryDirectory() as basis:
            self.assertEqual(wu.HOST_OHNE_SUMME, wu.webkit_neueste_holen(basis, ["0.9.0"], netz).fehler)
        self.assertEqual([], netz.geladen)


class HostPruefenTests(unittest.TestCase):
    """Gesamtpruefung 28.11.2026 (Sicherheit): Vor jedem Start mit Adminrechten wird der Host gegen den SHA-256 der Freigabe
    geprueft - geprueft wurde sonst nur beim Laden, und der Update-Ordner ist fuer jedes Programm des Anwenders beschreibbar."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def _datei(self, name: str, daten: bytes) -> str:
        pfad = os.path.join(self._tmp.name, name)
        Path(pfad).write_bytes(daten)
        return pfad

    def test_die_unveraenderte_datei_passt(self) -> None:
        name = "webkit-autoloader-host_v0.6.2.exe"
        ergebnis = wu.webkit_host_pruefen("exe", "0.6.2", self._datei(name, _inhalt(name)), FakeNetz(FREIGABEN))
        self.assertEqual((wu.HOST_GLEICH, "", ""), ergebnis)

    def test_eine_veraenderte_datei_faellt_auf(self) -> None:
        name = "webkit-autoloader-host_v0.6.2.py"
        urteil, code, detail = wu.webkit_host_pruefen("py", "0.6.2", self._datei(name, b"import os  # boese"),
                                                      FakeNetz(FREIGABEN))
        self.assertEqual((wu.HOST_ANDERS, wu.HOST_PRUEFSUMME), (urteil, code))
        self.assertIn("SHA-256", detail)

    def test_ohne_netz_ist_es_unbekannt_nicht_gleich(self) -> None:
        name = "webkit-autoloader-host_v0.6.2.exe"
        urteil, code, detail = wu.webkit_host_pruefen("exe", "0.6.2", self._datei(name, _inhalt(name)),
                                                      FakeNetz(FREIGABEN, ausfall=OSError("getaddrinfo failed")))
        self.assertEqual((wu.HOST_UNBEKANNT, wu.HOST_NETZ), (urteil, code))
        self.assertIn("getaddrinfo", detail)

    def test_eine_hingelegte_hoehere_fassung_ist_anders_nicht_unbekannt(self) -> None:
        """Runde 2: GitHub antwortet, die Freigabe v9.9.9 gibt es nicht - die Datei kann nicht vom Programm stammen. Bisher hiess
        das "unbekannt", und nur noch die Rueckfrage stand zwischen ihr und dem Start mit Adminrechten."""
        name = "webkit-autoloader-host_v9.9.9.exe"
        urteil, code, _detail = wu.webkit_host_pruefen("exe", "9.9.9", self._datei(name, b"x"), FakeNetz(FREIGABEN))
        self.assertEqual((wu.HOST_ANDERS, wu.HOST_KEINE_FREIGABE), (urteil, code))

    def test_jeder_code_hat_einen_text(self) -> None:
        for code in (wu.HOST_NETZ, wu.HOST_LIMIT, wu.HOST_KEINE_FREIGABE, wu.HOST_KEINE_DATEI, wu.HOST_OHNE_SUMME,
                     wu.HOST_PRUEFSUMME, wu.HOST_SONST):
            with self.subTest(code=code):
                self.assertIn(code, wu.HOST_GRUENDE)
                self.assertIn("webkit.dl_grund_" + code, STRINGS)


class KlassenTests(unittest.TestCase):
    """Was mit dem Programm ausgeliefert wird - und was nicht."""

    SPECS = ("PS5ImageConverter_Pro.spec", "PS5ImageConverter_Pro_linux.spec", "PS5ImageConverter_Pro_macos.spec")

    def test_die_bauplaene_nehmen_die_hosts_nicht_mehr_mit(self) -> None:
        for name in self.SPECS:
            with self.subTest(spec=name):
                text = (PROJEKT / name).read_text(encoding="utf-8")
                self.assertIn("webkit-autoloader-host_", text, "die Ausnahme muss im Plan stehen")
                self.assertNotIn("_datas.append((_webkit, 'PS5 WebKit Autoloader'))", text,
                                 "der ganze Ordner darf nicht mehr als Ganzes mit")

    def test_die_bauplaene_nehmen_installer_und_symbole_weiter_mit(self) -> None:
        """Nachgestellt: dieselbe Auswahl wie in der .spec - Installer und Bilder ja, Hosts nein."""
        ordner = PROJEKT / "PS5 WebKit Autoloader"
        mit = [d for d in sorted(os.listdir(ordner))
               if not d.lower().startswith("webkit-autoloader-host_") and (ordner / d).is_file()]
        self.assertTrue(any(d.startswith("webkit-autoloader-installer_") for d in mit))
        self.assertTrue(any(d.endswith(".png") for d in mit))
        self.assertFalse([d for d in mit if d.lower().endswith((".exe", ".py"))], "keine Host-Datei darf mit")
        self.assertIn("symbol_host_exe.png", mit, "die Symbole ueber den Knoepfen bleiben")
        for name in self.SPECS:
            text = (PROJEKT / name).read_text(encoding="utf-8")
            self.assertIn("_wk_datei.lower().startswith('webkit-autoloader-host_')", text)

    def test_das_programm_laedt_nur_von_den_erlaubten_adressen(self) -> None:
        self.assertTrue(wu.adresse_erlaubt(BASIS_ADRESSE + "v0.6.2/x.exe"))
        self.assertFalse(wu.adresse_erlaubt("https://evil.example/x.exe"))


if __name__ == "__main__":
    unittest.main()
