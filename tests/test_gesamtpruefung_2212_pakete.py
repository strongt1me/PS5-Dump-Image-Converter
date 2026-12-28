# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 22.12.2026 - Bereich Pakete (PS4/PS5-PKG, Dump Forge, OrbisPkgTool).

Zu jedem Befund gehoert eine Gegenprobe: ohne die Korrektur schlaegt der Test an. Kein Fenster, kein Netz, kein Werkzeug -
die Seite 7 wird ueber ein Schein-Objekt geprueft, das nur die Felder der beteiligten Methoden traegt.

PS5-PKG-Werkzeug (``ps5_pkg_werkzeug.lesen``)
* W1  Eine ``param.json``, die gueltiges JSON, aber kein Objekt ist, ergibt ein Paket ohne Titel (kein AttributeError)
* W2  Nach einer Ausnahme hinter dem Lauf des Werkzeugs bleibt kein ``ps5conv_pkgcover_*`` liegen

Seite 7 (``ps5_pkg_fenster``)
* S1  Ueberdeckende Pfade (Ordner + Datei darin, Ordner + Unterordner, dieselbe Datei zweimal) werden einmal gelesen
* S2  Derselbe Pfad zweimal in einem Stapel steht einmal in der Paketliste und in der gemerkten Bibliothek
* S3  AKTUALISIEREN liest eine gemerkte Bibliothek mit doppeltem Eintrag nur einmal
* S4  Ein TclError bei lebendem Fenster beendet den Takt nicht; ein geschlossenes Fenster beendet ihn
* S5  Eine Ausnahme im Takt verliert das Ende des Auftrags nicht

PS4-Sammlung (``ps4pkg_bibliothek.Zwischenspeicher``)
* Z1  ``"pakete"`` in falscher Form ergibt einen leeren Speicher, der weiter merkt und speichert
* Z2  Ein Eintrag in falscher Form gilt als nicht gemerkt und wird beim naechsten Speichern ersetzt

PS4-Aufgaben (``ps4pkg_aufgaben.arbeit_entpacken``, heute ohne Aufrufer im Programm)
* E1  Ein Fehler des Dateisystems beim Ordnen laesst kein ``<Ziel>.partial`` liegen
* E2  ABBRECHEN wirkt auch waehrend des Ordnens

PS4-Updates (``ps4pkg_updates.verzeichnis_auswerten``, heute ohne Aufrufer im Programm)
* U1  ``"pieces"`` in falscher Form ist ein unlesbares Verzeichnis (``None``), kein TypeError
* U2  Ein Stueck mit negativer Groesse oder negativem Versatz macht das Verzeichnis unlesbar

OrbisPkgTool (``orbispkg``)
* O1  Das Urteil von ``validate`` zaehlt als Wort - ``passcode`` und ``bypass`` sind kein ``PASS``
* O2  Die Zeilenmuster treffen dasselbe wie bisher, aber in linearer Zeit

Dump Forge (``forge_cli``)
* F1  Fortschritt und Stufen in falscher Form beenden den Lauf nicht
* F2  Zahlen und Pruefzeilen des Ergebnisses in falscher Form ergeben 0 bzw. keine Zeilen
"""
from __future__ import annotations

import json
import os
import random
import re
import sys
import tempfile
import threading
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from ps5_validator.ui import ps5_pkg_fenster  # noqa: E402 - legt kein Fenster an
from ps5_validator.utils import forge_cli, orbispkg  # noqa: E402
from ps5_validator.utils import ps4pkg_aufgaben as au  # noqa: E402
from ps5_validator.utils import ps4pkg_bibliothek as bib  # noqa: E402
from ps5_validator.utils import ps4pkg_updates as upd  # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz  # noqa: E402

F = ps5_pkg_fenster.Ps5PkgFenster
COVER = "ps5conv_pkgcover_"


def t(schluessel: str, **werte) -> str:
    return schluessel


class _Ordner(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.wo = Path(self._tmp.name)


# --------------------------------------------------------------------------------------------------------- ps5_pkg_werkzeug
class LesenParamFormTests(_Ordner):
    """W1/W2: ``lesen`` mit einem Schein-Werkzeug, das nur die ``param.json`` herausholt."""

    def _lesen(self, inhalt: str) -> "wz.PaketInfo":
        def laufen(werkzeug, argumente, **kw):
            ziel = Path(argumente[2], "sce_sys")
            ziel.mkdir(parents=True)
            (ziel / "param.json").write_text(inhalt, encoding="utf-8")
            return 0, ""

        kopf = {"size_bytes": 5, "package_type": "FullDebug", "content_id": "IV0000-PPSA00001_00-0000000000000000",
                "title_id": "PPSA00001", "drm_type": 0}
        with mock.patch.object(wz, "inspect", return_value=kopf), mock.patch.object(wz, "laufen", side_effect=laufen):
            return wz.lesen("werkzeug", str(self.wo / "spiel.pkg"), str(self.wo))

    def _cover_ordner(self) -> list:
        return sorted(n for n in os.listdir(self.wo) if n.startswith(COVER))

    def test_param_json_die_kein_objekt_ist_ergibt_ein_paket_ohne_titel(self) -> None:
        for inhalt in ("[]", "123", '"x"', "null", "true", "[" * 100000 + "]" * 100000):
            with self.subTest(inhalt=inhalt[:12]):
                info = self._lesen(inhalt)
                self.assertEqual(({}, "", "PPSA00001"), (info.param, info.titel, info.title_id))
                self.assertEqual("", info.version, "PaketInfo.version liest aus param - das muss ein Objekt bleiben")
                self.assertTrue(os.path.isdir(info.arbeit), "das Paket steht in der Liste: sein Cover-Ordner bleibt")
        gut = self._lesen(json.dumps({"contentVersion": "01.000.000",
                                      "localizedParameters": {"defaultLanguage": "de-DE", "de-DE": {"titleName": "Spiel"}}}))
        self.assertEqual(("Spiel", "01.000.000"), (gut.titel, gut.version))

    def test_nach_einer_ausnahme_hinter_dem_werkzeuglauf_bleibt_kein_cover_ordner(self) -> None:
        with mock.patch.object(wz, "titel_aus_param", side_effect=RuntimeError("kaputt")), self.assertRaises(RuntimeError):
            self._lesen('{"localizedParameters": {}}')
        self.assertEqual([], self._cover_ordner(), "ohne Rueckgabe kennt niemand den Ordner - er muss weg")


# ---------------------------------------------------------------------------------------------------------- ps5_pkg_fenster
class _ScheinSeite:
    """Nur die Felder, die die geprueften Methoden von Seite 7 anfassen - kein Tk."""

    _pakete_hinzufuegen = F._pakete_hinzufuegen
    _quellen_in = F._quellen_in
    _pkg_in = F._pkg_in
    _ist_quelldatei = staticmethod(F.__dict__["_ist_quelldatei"].__func__)
    _gelesen_uebernehmen = F._gelesen_uebernehmen
    _wahl_offen = F._wahl_offen
    _bibliothek_aktualisieren = F._bibliothek_aktualisieren

    def __init__(self) -> None:
        self.pakete: list = []
        self.aktuell = None
        self._sperre = threading.Lock()
        self._z = {"verworfen": set()}
        self._cover_ordner: list = []
        self.gestartet: list = []
        self.gemerkt: list = []
        self.gefuellt: list = []

    def _werkzeug(self):
        return "werkzeug"

    def _werkzeug_forge(self):
        return "forge"

    def _fehler(self, text) -> None:
        raise AssertionError(text)

    def _status(self, text) -> None:
        pass

    def _lese_status(self) -> str:
        return ""

    def t(self, schluessel, **werte) -> str:
        return schluessel

    def _einstellung(self, schluessel, vorgabe):
        return list(self.gemerkt) if schluessel == ps5_pkg_fenster.EINST_BIBLIOTHEK else vorgabe

    def _lesen_starten(self, pfade, bekannt=False, waehlen="") -> None:
        self.gestartet.append((list(pfade), bekannt, waehlen))

    def _bibliothek_speichern(self) -> None:
        self.gemerkt = [i.pfad for i in self.pakete]

    def _liste_fuellen(self, auswaehlen="") -> None:
        # Das echte ``_liste_fuellen`` traegt je Paket eine Zeile mit ``iid=info.pfad`` ein - eine doppelte iid ist dort ein TclError.
        pfade = [i.pfad for i in self.pakete]
        if len(set(pfade)) != len(pfade):
            raise tk.TclError("Item %s already exists" % pfade[0])
        self.gefuellt.append(pfade)

    def _paket_waehlen(self, gewaehlen_info, aus_liste=False) -> None:
        self.aktuell = gewaehlen_info


class PaketlisteDoppeltTests(_Ordner):
    """S1-S3: dasselbe Paket kommt nur einmal in die Liste."""

    def setUp(self) -> None:
        super().setUp()
        self.ordner = str(self.wo / "pkgs")
        self.unter = os.path.join(self.ordner, "sub")
        os.makedirs(self.unter)
        self.a = os.path.join(self.ordner, "a.pkg")
        self.b = os.path.join(self.unter, "b.pkg")
        for pfad in (self.a, self.b):
            Path(pfad).write_bytes(b"\x7fCNT" + bytes(64))

    def test_ueberdeckende_pfade_werden_nur_einmal_gelesen(self) -> None:
        faelle = {
            "Ordner + Datei darin": ([self.ordner, self.a], [self.a, self.b]),
            "Ordner + Unterordner": ([self.ordner, self.unter], [self.a, self.b]),
            "dieselbe Datei zweimal": ([self.a, self.a], [self.a]),
            "andere Schreibweise": ([self.a, os.path.join(self.ordner, ".", "a.pkg")], [self.a]),
            "Datei vor dem Ordner": ([self.b, self.ordner], [self.b, self.a]),
        }
        for name, (abgelegt, erwartet) in faelle.items():
            with self.subTest(fall=name):
                s = _ScheinSeite()
                s._pakete_hinzufuegen(list(abgelegt), waehlen=True)
                pfade, bekannt, waehlen = s.gestartet[0]
                self.assertEqual(erwartet, pfade, "jeder Ort einmal, in der Reihenfolge des ersten Vorkommens")
                self.assertEqual((False, erwartet[0], erwartet[0]), (bekannt, waehlen, s._wahl_offen))
        s = _ScheinSeite()                                    # schon in der Liste: wie bisher wird nur das erste neu gelesen
        s.pakete = [wz.PaketInfo(pfad=self.a), wz.PaketInfo(pfad=self.b)]
        s._pakete_hinzufuegen([self.ordner, self.a], waehlen=True)
        self.assertEqual(([self.a], True, self.a), s.gestartet[0])

    def test_derselbe_pfad_zweimal_in_einem_stapel_steht_einmal_in_der_liste(self) -> None:
        s = _ScheinSeite()
        erst, dann, anders = wz.PaketInfo(pfad=self.a, titel="erst"), wz.PaketInfo(pfad=self.a, titel="dann"), wz.PaketInfo(pfad=self.b)
        erst.arbeit, dann.arbeit = str(self.wo / "c1"), str(self.wo / "c2")
        s._gelesen_uebernehmen([erst, anders, dann], "")
        self.assertEqual([self.a, self.b], [i.pfad for i in s.pakete])
        self.assertIs(dann, s.pakete[0], "das zuletzt Gelesene gilt - wie beim erneuten Lesen eines vorhandenen Pakets")
        self.assertEqual([self.a, self.b], s.gemerkt, "die gemerkte Bibliothek traegt den Pfad einmal")
        self.assertEqual([[self.a, self.b]], s.gefuellt, "die Liste nimmt den Stapel an")
        self.assertEqual([erst.arbeit, dann.arbeit], s._cover_ordner, "beide Cover-Ordner werden beim Schliessen entfernt")
        neu = wz.PaketInfo(pfad=self.a, titel="neu")           # noch einmal gelesen: ersetzt, nicht angehaengt
        s._gelesen_uebernehmen([neu], "")
        self.assertEqual([neu, anders], s.pakete)
        # Schon in der Liste UND zweimal im Stapel: bis zum 22.12.2026 ``ValueError: list.index(x): x not in list`` - die Bibliothek
        # wurde dann nicht gespeichert und die Liste nicht neu gefuellt.
        zwei = wz.PaketInfo(pfad=self.a, titel="zwei")
        s._gelesen_uebernehmen([wz.PaketInfo(pfad=self.a, titel="eins"), zwei], "")
        self.assertEqual([zwei, anders], s.pakete)
        self.assertEqual([self.a, self.b], s.gefuellt[-1])

    def test_aktualisieren_liest_eine_gemerkte_bibliothek_mit_doppeltem_eintrag_nur_einmal(self) -> None:
        s = _ScheinSeite()
        s.gemerkt = [self.a, self.b, self.a, str(self.wo / "fehlt.pkg"), 5]
        s._bibliothek_aktualisieren()
        self.assertEqual([([self.a, self.b], False, "")], s.gestartet)


class _ScheinTakt:
    _takt = F._takt

    def __init__(self, fehler: "Exception | None", lebt: "bool | None" = True) -> None:
        self._schliesst = False
        self._takt_id = None
        self.fehler = fehler
        self.takte = 0
        self.win = mock.Mock()
        self.win.after.return_value = "after#1"
        if lebt is None:
            self.win.winfo_exists.side_effect = tk.TclError("application has been destroyed")
        else:
            self.win.winfo_exists.return_value = int(lebt)

    def _takt_arbeiten(self) -> None:
        self.takte += 1
        if self.fehler is not None:
            raise self.fehler


class TaktTests(unittest.TestCase):
    """S4/S5: der Takt von Seite 7."""

    PROTOKOLL = "PS5Converter.ui.ps5_pkg_fenster"

    def test_ein_tcl_fehler_bei_lebendem_fenster_beendet_den_takt_nicht(self) -> None:
        s = _ScheinTakt(tk.TclError("Item C:/pkgs/a.pkg already exists"))
        with self.assertLogs(self.PROTOKOLL, level="ERROR") as protokoll:
            s._takt()
            s._takt()
            s.fehler = tk.TclError("ein anderer Fehler")
            s._takt()
        self.assertEqual(3, s.win.after.call_count, "nach jedem Takt wird der naechste eingeplant")
        self.assertEqual(((ps5_pkg_fenster.TAKT_MS, s._takt),), tuple(c.args for c in s.win.after.call_args_list[:1]))
        self.assertEqual("after#1", s._takt_id)
        self.assertEqual(2, len(protokoll.records), "derselbe Fehler steht einmal im Protokoll, ein neuer wieder")
        s.fehler = None                                        # ein sauberer Takt: derselbe Fehler danach wird wieder gemeldet
        s._takt()
        s.fehler = tk.TclError("ein anderer Fehler")
        with self.assertLogs(self.PROTOKOLL, level="ERROR"):
            s._takt()
        for name, lebt, schliesst in (("Fenster zerstoert", False, False), ("Tk beendet", None, False), ("schliesst", True, True)):
            with self.subTest(fall=name):
                weg = _ScheinTakt(tk.TclError("invalid command name"), lebt)
                weg._schliesst = schliesst
                weg._takt()
                self.assertEqual(0, weg.win.after.call_count, "ein geschlossenes Fenster beendet den Takt")

    def test_eine_ausnahme_im_takt_verliert_das_auftragsende_nicht(self) -> None:
        ende = {"ok": True}
        s = mock.MagicMock()
        s._sperre = threading.Lock()
        s._z = {"zeilen": [], "prozent": None, "schritt_text": None, "fertig": ende, "letztes_ende": None, "gelesen": [([], "")],
                "lesen_laeuft": 0, "gesamt": None, "scan": [], "bericht": [], "groesse": [], "groesse_zaehler": {}, "nachlauf": []}
        s._job = {"art": "pruefen", "zeichen": None}
        s._uebergabe = None
        s._groesse_status = ""
        s.aktuell = None
        s._gelesen_uebernehmen.side_effect = tk.TclError("Item C:/pkgs/a.pkg already exists")
        with self.assertRaises(tk.TclError):
            F._takt_arbeiten(s)
        s._job_beendet.assert_not_called()
        self.assertIs(ende, s._z["fertig"], "das Ende des Auftrags wartet auf den naechsten Takt")
        self.assertIs(ende, s._z["letztes_ende"], "programmende sieht es weiterhin")
        F._takt_arbeiten(s)                                    # der naechste Takt: nichts mehr zu uebernehmen, der Auftrag endet
        s._job_beendet.assert_called_once_with(ende)
        self.assertIsNone(s._z["fertig"], "abgeholt: ein weiterer Takt beendet den Auftrag nicht noch einmal")
        F._takt_arbeiten(s)
        s._job_beendet.assert_called_once_with(ende)


# -------------------------------------------------------------------------------------------------------- ps4pkg_bibliothek
class ZwischenspeicherFormTests(_Ordner):
    """Z1/Z2: die eigene Datei ``ps4dib_sammlung.json`` in falscher Form."""

    def setUp(self) -> None:
        super().setUp()
        self.datei = str(self.wo / "ps4dib_sammlung.json")
        self.paket = str(self.wo / "spiel.pkg")
        self.eintrag = bib.PkgEintrag(pfad=self.paket, groesse=1000, geaendert=1700000000.5, lesbar=True, titel="Spiel")

    def _schreiben(self, pakete) -> None:
        Path(self.datei).write_text(json.dumps({"fassung": bib.Zwischenspeicher.FASSUNG, "pakete": pakete}), encoding="utf-8")

    def _geheilt(self, speicher: "bib.Zwischenspeicher") -> None:
        speicher.merken(self.eintrag)
        speicher.speichern()
        wieder = bib.Zwischenspeicher(self.datei).holen(self.paket, 1000, 1700000000.5)
        self.assertEqual(self.eintrag, wieder, "nach dem Speichern steht der Eintrag wieder richtig in der Datei")

    def test_pakete_in_falscher_form_ergibt_einen_leeren_speicher_der_weiter_merkt(self) -> None:
        for pakete in (5, [1, 2], None, True):
            with self.subTest(pakete=pakete):
                self._schreiben(pakete)
                speicher = bib.Zwischenspeicher(self.datei)
                self.assertIsNone(speicher.holen(self.paket, 1000, 1700000000.5))
                self._geheilt(speicher)

    def test_ein_eintrag_in_falscher_form_gilt_als_nicht_gemerkt(self) -> None:
        schluessel = bib.Zwischenspeicher._schluessel(self.paket)
        gut = {"groesse": 1000, "geaendert": 1700000000.5, "eintrag": {"pfad": self.paket, "groesse": 1000, "titel": "Spiel"}}
        faelle = {
            "Zahl": 5, "Liste": [1, 2], "Text": "abc",
            "ohne eintrag": {"groesse": 1000, "geaendert": 1700000000.5},
            "Zeit als Text": dict(gut, geaendert="gestern"),
            "Zeit leer": dict(gut, geaendert=None),
            "Zeit als Liste": dict(gut, geaendert=[1]),
            "Zeit keine Zahl": dict(gut, geaendert=float("nan")),
            "eintrag als Zahl": dict(gut, eintrag=5),
            "eintrag mit fremdem Feld": dict(gut, eintrag={"pfad": self.paket, "gibt_es_nicht": 1}),
        }
        for name, roh in faelle.items():
            with self.subTest(fall=name):
                self._schreiben({schluessel: roh})
                speicher = bib.Zwischenspeicher(self.datei)
                self.assertIsNone(speicher.holen(self.paket, 1000, 1700000000.5))
                self._geheilt(speicher)
        self._schreiben({schluessel: gut})                     # ein richtiger Eintrag wird wie bisher geliefert ...
        speicher = bib.Zwischenspeicher(self.datei)
        self.assertEqual("Spiel", speicher.holen(self.paket, 1000, 1700000000.5).titel)
        self.assertIsNone(speicher.holen(self.paket, 1001, 1700000000.5), "... und bei anderer Groesse oder Zeit nicht")
        self.assertIsNone(speicher.holen(self.paket, 1000, 1700000001.5))


# ---------------------------------------------------------------------------------------------------------- ps4pkg_aufgaben
class EntpackenOrdnenTests(_Ordner):
    """E1/E2: ``arbeit_entpacken`` beim Ordnen (``dump_ordner_machen``) - mit einem Schein-Werkzeug."""

    def setUp(self) -> None:
        super().setUp()
        self.pkg = self.wo / "spiel.pkg"
        self.pkg.write_bytes(b"x" * 1000)
        self.ziel = self.wo / "aus" / "CUSA00001"
        self.teil = Path(str(self.ziel) + ".partial")
        self.a = au.Aufgabe(kennung=1, art="entpacken", titel="x")
        self.inhalt: dict = {}
        for name, ersatz in (("liste", self._liste), ("entpacken", self._entpacken)):
            p = mock.patch.object(orbispkg, name, side_effect=ersatz)
            p.start()
            self.addCleanup(p.stop)

    def _liste(self, paket, **kw):
        return [orbispkg.ListenEintrag(False, len(daten), name) for name, daten in self.inhalt.items()]

    def _entpacken(self, paket, ziel, **kw):
        for name, daten in self.inhalt.items():
            pfad = Path(ziel, *name.split("/"))
            pfad.parent.mkdir(parents=True, exist_ok=True)
            pfad.write_bytes(daten)
        return orbispkg.EntpackErgebnis(ok=True, dateien_ok=len(self.inhalt), dateien_gesamt=len(self.inhalt))

    def test_ein_fehler_des_dateisystems_beim_ordnen_laesst_keinen_teil_liegen(self) -> None:
        # ``Image0/sce_sys`` ist eine Datei: Sie kommt in die Wurzel, und der Ordner ``sce_sys`` fuer ``Sc0`` laesst sich nicht anlegen.
        self.inhalt = {"Image0/eboot.bin": b"E", "Image0/sce_sys": b"kein Ordner", "Sc0/param.sfo": b"S"}
        with self.assertRaises(OSError):
            au.arbeit_entpacken(self.a, str(self.pkg), str(self.ziel), t)
        self.assertFalse(self.teil.exists(), "der Teil muss weg - sonst liegt er bis zum naechsten Lauf im Zielordner")
        self.assertFalse(self.ziel.exists())

    def test_abbrechen_wirkt_auch_waehrend_des_ordnens(self) -> None:
        self.inhalt = {"Image0/eboot.bin": b"E", "Image0/daten/a.bin": b"A", "Sc0/param.sfo": b"S"}
        echt = self.a.melden

        def melden(text, prozent=None):
            echt(text, prozent)
            if text == "ps4ota.status_ordnen":
                self.a.abbruch.set()                           # der Anwender drueckt ABBRECHEN, sobald "ordnen" im Status steht

        with mock.patch.object(self.a, "melden", side_effect=melden), self.assertRaises(au.AufgabeAbgebrochen):
            au.arbeit_entpacken(self.a, str(self.pkg), str(self.ziel), t)
        self.assertFalse(self.teil.exists())
        self.assertFalse(self.ziel.exists(), "ein abgebrochener Lauf bekommt den richtigen Namen nicht")
        self.assertEqual("", self.a.ergebnis)


# ----------------------------------------------------------------------------------------------------------- ps4pkg_updates
class UpdateVerzeichnisTests(unittest.TestCase):
    """U1/U2: ``verzeichnis_auswerten`` - "None bei unlesbarem Inhalt"."""

    GUT = {"originalFileSize": 2500, "packageDigest": "AB", "numberOfSplitFiles": 2,
           "pieces": [{"url": "http://dl.example/1.pkg", "fileOffset": 1000, "fileSize": 1500, "hashValue": "CD"},
                      {"url": "http://dl.example/0.pkg", "fileOffset": 0, "fileSize": 1000, "hashValue": "EF"}]}

    def test_pieces_in_falscher_form_ist_ein_unlesbares_verzeichnis(self) -> None:
        for pieces in (5, 1.5, True, "abc", {"url": "http://dl.example/1.pkg"}):
            with self.subTest(pieces=pieces):
                self.assertIsNone(upd.verzeichnis_auswerten(json.dumps(dict(self.GUT, pieces=pieces))))
        verz = upd.verzeichnis_auswerten(json.dumps(self.GUT))  # ein richtiges Verzeichnis wie bisher
        self.assertEqual((2500, 2, [0, 1000], [1000, 1500]),
                         (verz.gesamtgroesse, verz.anzahl, [x.versatz for x in verz.teile], [x.groesse for x in verz.teile]))
        for leer in ({}, {"pieces": None}, {"pieces": []}, {"pieces": [{"fileSize": 5}, "x", None]}):
            with self.subTest(leer=leer):
                self.assertEqual([], upd.verzeichnis_auswerten(json.dumps(leer)).teile)

    def test_ein_stueck_mit_negativer_groesse_oder_negativem_versatz_macht_das_verzeichnis_unlesbar(self) -> None:
        for feld in ("fileSize", "fileOffset"):
            with self.subTest(feld=feld):
                roh = json.loads(json.dumps(self.GUT))
                roh["pieces"][0][feld] = -3
                self.assertIsNone(upd.verzeichnis_auswerten(json.dumps(roh)),
                                  "einzelne Stuecke wegzulassen ergaebe ein Paket mit Loch - das ganze Verzeichnis gilt nicht")


# ----------------------------------------------------------------------------------------------------------------- orbispkg
class OrbisUrteilTests(unittest.TestCase):
    """O1: ``validate_auswerten``. Die drei ersten Zeilen sind am OrbisPkgTool 1.0.0 gemessen (22.12.2026)."""

    STUFEN = "  [1/8] Validating package header + entry table\n  [8/8] Validating complete\n"

    def test_das_urteil_zaehlt_als_wort(self) -> None:
        warnungen = ("  [warn] digests sc_entries1_hash @0x100: stored digest is all-zero - typical for fake PKGs\n"
                     "  [warn] digests header_digest @0xFE0: stored digest is all-zero - typical for fake PKGs\n")
        echt = {"Validation: PASS": True, "Validation: PASS (with 2 warning(s))": True, "Validation: FAIL": False}
        fremd = {"Validation: FAILED (passcode mismatch)": False, "Validation: FAIL - bypass detected": False,
                 "Validation: FAIL (0 of 8 stages passed)": False, "Validation: PASSED": True, "validation: pass": True,
                 "Validation: PASSED (0 failed)": True, "Validation: 10 failed": False,
                 "Validation: compass": False}
        for zeile, bestanden in {**echt, **fremd}.items():
            with self.subTest(zeile=zeile):
                erg = orbispkg.validate_auswerten(self.STUFEN + warnungen + zeile + "\n  Reason: Grund in eigener Zeile\n")
                self.assertEqual((bestanden, "Grund in eigener Zeile", 2), (erg.bestanden, erg.grund, len(erg.stufen)))
        self.assertFalse(orbispkg.validate_auswerten("irgendwas").bestanden)


class OrbisMusterTests(unittest.TestCase):
    """O2: die Zeilenmuster von ``extract -v``, ``repack`` und ``merge``."""

    #: Die Muster bis zum 22.12.2026 - der Massstab fuer "trifft dasselbe".
    BISHER = {"_ENTPACK_FORTSCHRITT": r"^\s*\[\s*(\d+)%\]\s+(\d+)/(\d+)\s+(.*?)\s*$",
              "_SCHRITT": r"^\s*\[(\d+)/(\d+)\]\s+(.*?)\s*$",
              "_STUFE": r"^\[([^\]]+)\]\s*(.*?)\s*$"}
    KOPF = {"_ENTPACK_FORTSCHRITT": "  [ 83%] 31/37  ", "_SCHRITT": "[3/5] ", "_STUFE": "[Extracting base] "}
    ZEICHEN = ["a", "b", "/", ".", "[", "]", "%", "1", "7", " ", " ", " ", "\t", "\n", "\r", "\x0b", "\x1c", "\x85", "\xa0", "\u2028",
               "\u3000", "\u00e4"]
    ECHT = ["  [ 83%] 31/37  Image0/eboot.bin", "[100%] 37/37 Sc0/param.sfo", "  [  0%] 1/2    a b  c ", "[3/5] Generating GP4 project...",
            "[1/8] Header digests", "[Extracting base] 12%", "[Building]", "[x]   ", "[ 5%] 1/2", "[ 5%] 1/2 ", "[1/2]", "[1/2] ", "",
            "[a] \n", "[a] b\n", "[a] b\n\n", "[a] b\nc", "[1/2] \n x", "[ 1%] 1/2 \n"]

    def test_die_muster_treffen_dasselbe_wie_bisher_in_linearer_zeit(self) -> None:
        zufall = random.Random(2212)
        for name, bisher in self.BISHER.items():
            muster, alt = getattr(orbispkg, name), re.compile(bisher)
            with self.subTest(muster=name, art="Laufzeit"):
                # Ein Leerraumlauf mitten im Text: bisher quadratisch (12.000 Leerzeichen: rund 2 s), jetzt unter einer Millisekunde.
                zeile = self.KOPF[name] + "a" + " " * 12000 + "b"
                beginn = time.perf_counter()
                treffer = muster.match(zeile)
                dauer = time.perf_counter() - beginn
                self.assertEqual("a" + " " * 12000 + "b", treffer.group(muster.groups))
                self.assertLess(dauer, 0.5, "die Zeile haelt den Lesefaden des Werkzeugs auf")
            with self.subTest(muster=name, art="Treffer"):
                zeilen = list(self.ECHT)
                for _ in range(4000):
                    rumpf = "".join(zufall.choice(self.ZEICHEN) for _ in range(zufall.randint(0, 12)))
                    zeilen += [self.KOPF[name] + rumpf, self.KOPF[name].strip() + rumpf, rumpf]
                for zeile in zeilen:
                    soll, ist = alt.match(zeile), muster.match(zeile)
                    self.assertEqual(soll and (soll.groups(), soll.span()), ist and (ist.groups(), ist.span()), repr(zeile))
        self.assertEqual((83, 31, 37, "Image0/eboot.bin"), orbispkg.entpack_fortschritt("  [ 83%] 31/37  Image0/eboot.bin  "))
        self.assertEqual((3, 5, "Generating GP4 project..."), orbispkg.schritt_auswerten("[3/5] Generating GP4 project..."))
        self.assertEqual(("Extracting base", "12%"), orbispkg.stufe_auswerten("[Extracting base] 12%"))


# ---------------------------------------------------------------------------------------------------------------- forge_cli
class ForgeStromFormTests(_Ordner):
    """F1/F2: Forges Ereignisstrom mit Feldern in falscher Form. Zugesagt ist ``wz.Fehler`` - nichts anderes darf herauskommen."""

    @staticmethod
    def _ereignis(art: str, **felder) -> str:
        return json.dumps({"kind": art, **felder})

    def test_fortschritt_und_stufen_in_falscher_form_beenden_den_lauf_nicht(self) -> None:
        gemeldet: list = []
        strom = forge_cli._Strom(None, lambda prozent, stufe: gemeldet.append((prozent, stufe)))
        for felder in ({"done": 1, "total": "viel"}, {"done": "viel", "total": 2}, {"done": [1], "total": {"a": 1}},
                       {"done": 1, "total": 1e999}, {"done": 1}, {"done": None, "total": None}):
            strom.jede(self._ereignis("progress", stage="write", **felder))
        self.assertEqual([(0, "write")] * 6, gemeldet, "ohne brauchbare Zahl steht der Balken - der Lauf geht weiter")
        strom.jede(self._ereignis("progress", stage="write", done=1, total=2))
        strom.jede(self._ereignis("progress", stage="verify", done="3", total="4"))
        strom.jede(self._ereignis("progress", stage="finalize", done=5, total=5))
        self.assertEqual([(50, "write"), (75, "verify"), (99, "finalize")], gemeldet[6:], "richtige Werte wie bisher")
        for stufen in (5, "abc", {"scan": 1}, None, True):
            with self.subTest(stufen=stufen):
                strom.jede(self._ereignis("stages", stages=stufen))
                self.assertEqual([], strom.stufen)
        strom.jede(self._ereignis("stages", stages=["scan", "write"]))
        self.assertEqual(["scan", "write"], strom.stufen)

    def _bauen(self, **ok) -> "forge_cli.ForgeBau":
        ziel = self.wo / "spiel.pkg"
        ziel.write_bytes(b"12345")

        def laufen(werkzeug, argumente, zeile=None, **kw):
            zeile(self._ereignis("done", result={"Ok": {"output": str(ziel), **ok}}))
            return 0, ""

        with mock.patch.object(forge_cli.wz, "laufen", side_effect=laufen):
            return forge_cli._ausfuehren("forge", ["convert"], str(ziel), zeile=None, fortschritt=None, abbruch=None, popen_extra=None)

    def test_zahlen_und_pruefzeilen_des_ergebnisses_in_falscher_form(self) -> None:
        bau = self._bauen(bytes="viel", files=[1], checks=5,
                          verify={"mode": "full", "checked_bytes": "alle", "total_bytes": None, "samples": {"n": 1}})
        self.assertEqual((0, 0, [], "full", 0, 0, 0),
                         (bau.bytes, bau.dateien, bau.pruefungen, bau.modus, bau.geprueft_bytes, bau.gesamt_bytes, bau.proben))
        self.assertEqual([], self._bauen(checks="abc").pruefungen, "ein Text ist keine Liste von Pruefzeilen")
        gut = self._bauen(bytes=5, files="2", checks=["fpkg verify: ok", 7],
                          verify={"mode": "fast", "checked_bytes": 4, "total_bytes": 5, "samples": 3})
        self.assertEqual((5, 2, ["fpkg verify: ok", "7"], "fast", 4, 5, 3),
                         (gut.bytes, gut.dateien, gut.pruefungen, gut.modus, gut.geprueft_bytes, gut.gesamt_bytes, gut.proben))


if __name__ == "__main__":
    unittest.main()
